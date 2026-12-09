"""Build-failure triage: the model reads the log, code checks what it claims."""

from __future__ import annotations

import json
import re

from . import llm

CLASSES = {
    "dependency": "pin or add the package version in the lock file, then rebuild the lock",
    "base_image": "re-resolve the base image digest and update the FROM line",
    "arch": "build the missing platform wheel or binary, or run that arch on a native runner",
    "disk": "prune the runner's build cache or give the job a larger volume",
    "auth": "refresh the registry credential the job uses; check its push scope",
    "test": "the image built; fix the failing test before publishing",
    "unknown": "not enough in the log: rerun with --progress=plain and page the owner",
}

RULES = [
    ("disk", r"no space left on device"),
    ("auth", r"unauthorized|403 forbidden|denied: |authentication required"),
    ("arch", r"exec format error|no matching distribution.*(aarch64|arm64)|"
             r"wrong ELF class|qemu: uncaught"),
    ("base_image", r"manifest unknown|failed to resolve source metadata|base.*not found"),
    ("dependency", r"no matching distribution|could not find a version|hash.*do not match|"
                   r"unable to locate package|ResolutionImpossible"),
    ("test", r"\d+ failed|AssertionError|smoke test.*fail"),
]

SYSTEM = (
    "You triage container build failures. Reply with JSON only: "
    '{"class": one of ' + "|".join(CLASSES) + ', "step": "the failing build step", '
    '"evidence": "one line copied exactly from the log", "fix": "one short sentence"}. '
    "Use unknown if the log does not show the cause."
)


def rules(log: str) -> dict:
    step = next((line.strip() for line in log.splitlines()
                 if re.search(r"^#\d+ \[|^> \[|^Step ", line.strip())), "")
    for line in log.splitlines():
        for name, pattern in RULES:
            if re.search(pattern, line, re.I):
                return {"class": name, "step": step, "evidence": line.strip(),
                        "fix": CLASSES[name]}
    return {"class": "unknown", "step": step, "evidence": "", "fix": CLASSES["unknown"]}


def validate(reply: str, log: str) -> tuple[dict | None, str]:
    m = re.search(r"\{.*\}", reply, re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        d = None
    if not isinstance(d, dict):
        return None, "the reply was not JSON"
    if d.get("class") not in CLASSES:
        return None, "the class is not one of the allowed ones"
    evidence = str(d.get("evidence", "")).strip()
    squeezed = " ".join(log.split())
    quoted = len(evidence) >= 8 and " ".join(evidence.split()) in squeezed
    if d["class"] != "unknown" and not quoted:
        return None, "the quoted evidence is not in the log"
    return {"class": d["class"], "step": str(d.get("step", ""))[:200], "evidence": evidence[:300],
            "fix": CLASSES[d["class"]], "suggestion": str(d.get("fix", ""))[:300]}, ""


def triage(log: str, visitor: str = "", use_model: bool = True) -> dict:
    base = rules(log)
    if not use_model:
        return {**base, "source": "rules", "note": "pattern rules, no model asked"}
    try:
        answer = llm.chat(SYSTEM, log[-1800:], visitor=visitor, max_tokens=160)
    except llm.GatewayUnavailable as exc:
        return {**base, "source": "rules", "note": f"no model available ({exc}); pattern rules"}
    who = f"{answer['model']} ({answer['tier']} tier)"
    checked, why = validate(answer["text"], log)
    if checked is None:
        return {**base, "source": "rules", "note": f"{who} answered, rejected: {why}"}
    note = f"written by {who}; quoted line found in the log"
    if base["class"] not in ("unknown", checked["class"]):
        note += f". Pattern rules say {base['class']}: check before acting"
    return {**checked, "source": "model", "note": note}
