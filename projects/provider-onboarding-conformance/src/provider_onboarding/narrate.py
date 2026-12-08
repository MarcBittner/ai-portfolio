"""Launch brief: the model phrases the report, code verifies every claim it cites."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

CITE = re.compile(r"\[([a-z]+\.[a-z_]+)\]")


def template(report: dict) -> str:
    fixed = [c["id"] for c in report["checks"] if c["final"] == "fixed"]
    failed = report["blockers"]
    head = (f"{report['spec']['name']} is ready for day-zero launch."
            if report["ready"] else f"{report['spec']['name']} is NOT ready for launch.")
    parts = [head]
    if fixed:
        parts.append(f"{len(fixed)} wire differences are absorbed by the adapter ("
                     + ", ".join(f"[{i}]" for i in fixed[:4]) + ").")
    if failed:
        parts.append("Blocked on " + ", ".join(f"[{i}]" for i in failed) + ": ask the provider to fix them.")
    return " ".join(parts)


NEGATED = re.compile(r"\b(not|n't|never|isn't|cannot|blocked|blocker)\b", re.I)
READY = re.compile(r"\bready\b|\bgo(es)? live\b|\blaunch(ed)?\b", re.I)


def _reject(text: str, cited: list[str], bad: list[str], report: dict) -> str | None:
    if bad:
        return f"cites unknown ids {bad}"
    if not cited:
        return "cites no check id"
    if len(text) > 600:
        return "too long"
    if report["ready"] and NEGATED.search(text):
        return "says blocked/not ready but the report is ready"
    if not report["ready"]:
        if not set(report["blockers"]) & set(cited):
            return "does not cite a blocking check"
        if READY.search(text) and not NEGATED.search(text):
            return "claims readiness but the report has blockers"
    return None


def _call(url: str, system: str, prompt: str, visitor: str) -> dict:
    req = urllib.request.Request(
        url.rstrip("/") + "/v1/chat/completions", method="POST",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor[:80]})
    with urllib.request.urlopen(req, timeout=50) as r:
        return json.loads(r.read())


def brief(report: dict, gateway_url: str, visitor: str) -> dict:
    base = {"text": template(report), "source": "template", "tier": None, "note": None}
    if not gateway_url:
        base["note"] = "no gateway configured"
        return base
    facts = "; ".join(f"[{c['id']}] {c['final']}" for c in report["checks"] if c["final"] != "pass"
                      and c["final"] != "n/a") or "all checks pass"
    verdict = ("The provider is ready to launch." if report["ready"] else
               "The provider is NOT ready to launch; blocked by "
               + ", ".join(f"[{b}]" for b in report["blockers"]) + ".")
    prompt = (f"Provider {report['spec']['name']}. {verdict} Check results: {facts}. "
              "Write two sentences for the launch channel that state the verdict. "
              "Cite check ids in square brackets exactly as given.")
    try:
        out = _call(gateway_url, "You write terse launch briefs for an API platform team.",
                    prompt, visitor)
    except (urllib.error.URLError, OSError, ValueError) as e:
        base["note"] = f"gateway unreachable ({type(e).__name__}); template shown"
        return base
    text = (out["choices"][0]["message"]["content"] or "").strip()
    tier = f"{out.get('x_tier')}: {out.get('x_label') or out.get('model')}"
    ids = {c["id"] for c in report["checks"]}
    cited = CITE.findall(text)
    bad = [c for c in cited if c not in ids]
    if out.get("x_tier") == "offline":
        base.update(tier=tier, note="gateway answered from its offline tier; template shown")
    elif reason := _reject(text, cited, bad, report):
        base.update(tier=tier, note=f"model output rejected: {reason}; template shown")
    else:
        base.update(text=text, source="model", tier=tier)
    return base
