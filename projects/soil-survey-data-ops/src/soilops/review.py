"""Change review: deterministic checks on a unified diff, then a model explanation that must stay grounded in them."""

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

RULES = [
    ("sql-injection", "high", re.compile(r"""execute\(\s*(f["']|["'][^"']*["']\s*(\+|%)|.*\.format\()"""),
     "SQL built from strings", "Use placeholders: execute(sql, params)."),
    ("hardcoded-secret", "high", re.compile(r"""(?i)(api[_-]?key|secret|password|token)\s*=\s*["'][^"']{6,}["']"""),
     "credential committed in source", "Read it from the environment and rotate the exposed value."),
    ("tls-verification-off", "high", re.compile(r"verify\s*=\s*False"),
     "TLS verification disabled", "Remove verify=False and trust the proper CA bundle."),
    ("dynamic-code", "high", re.compile(r"\b(eval|exec)\("),
     "dynamic code execution on input", "Parse the input explicitly instead of evaluating it."),
    ("disabled-test", "medium", re.compile(r"(@pytest\.mark\.skip|\.skip\(|xit\(|@unittest\.skip)"),
     "a test was switched off", "Fix or delete the test; do not leave it skipped."),
    ("swallowed-error", "medium", re.compile(r"except\s*(Exception)?\s*:\s*(pass)?\s*$"),
     "errors swallowed without a log or re-raise", "Catch the specific error and log it with the request id."),
    ("unbounded-query", "low", re.compile(r"""(?i)select\s+\*\s+from\s+\w+\s*["']?\s*\)?\s*$"""),
     "query with no WHERE or LIMIT", "Filter by field id and page the result."),
]

SYSTEM = (
    "You are a senior reviewer. In at most two short sentences tell the author the most important finding and the fix. "
    "Use only the facts given. Do not add numbers that are not in the facts."
)
MAX_TOKENS = 70
TIMEOUT = 40


@dataclass
class Finding:
    rule: str
    severity: str
    line: int
    code: str
    problem: str
    fix: str


def scan(diff: str) -> list[Finding]:
    out: list[Finding] = []
    for no, raw in enumerate(diff.splitlines(), start=1):
        if not raw.startswith("+") or raw.startswith("+++"):
            continue
        code = raw[1:]
        for rule, sev, pat, problem, fix in RULES:
            if pat.search(code):
                out.append(Finding(rule, sev, no, code.strip()[:160], problem, fix))
    return out


def verdict(findings: list[Finding]) -> str:
    sevs = {f.severity for f in findings}
    if "high" in sevs:
        return "block"
    return "changes requested" if sevs else "approve"


def _numbers(t: str) -> set[str]:
    return set(re.findall(r"\d+", t))


def template(findings: list[Finding]) -> str:
    if not findings:
        return "No findings in the added lines."
    f = findings[0]
    return f"{f.problem} on line {f.line} ({f.rule}, {f.severity}). Fix: {f.fix}"


def explain(findings: list[Finding], visitor: str = "") -> dict:
    fallback = template(findings)
    if not findings or not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": fallback, "tier": "offline", "label": "deterministic template (no model call)", "grounded": True}
    facts = "; ".join(f"{f.rule} {f.severity} line {f.line}: {f.problem}; fix: {f.fix}" for f in findings[:3])
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": facts}], "max_tokens": MAX_TOKENS}
    try:
        req = urllib.request.Request(
            os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"content-type": "application/json", "x-visitor-id": visitor},
        )
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read())
        text = data["choices"][0]["message"]["content"].strip()
        tier, label = str(data.get("x_tier", "")), str(data.get("x_label", ""))
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return {"text": fallback, "tier": "offline", "label": "gateway unreachable: deterministic template", "grounded": True}
    if tier == "offline" or not text:
        return {"text": fallback, "tier": "offline", "label": label or "gateway offline tier: deterministic template", "grounded": True}
    if len(text) > 600 or not _numbers(text) <= _numbers(facts):
        return {"text": fallback, "tier": tier, "label": f"{label}: reply rejected (stated a number not in the findings), template shown", "grounded": False}
    return {"text": text, "tier": tier, "label": label, "grounded": True}
