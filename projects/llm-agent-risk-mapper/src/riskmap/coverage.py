"""Which OWASP LLM Top 10 items this tool has a rule for, and which it does not."""

from __future__ import annotations

from .frameworks import ATLAS, OWASP
from .prompts import RULES

AGENT_RULES = {
    "AGT01": ("Wildcard permission", ["LLM06"], ["AML.T0053"]),
    "AGT02": ("Write action without human approval", ["LLM06"], ["AML.T0053"]),
    "AGT03": ("Shared or long-lived credential", ["LLM06", "LLM02"], ["AML.T0057"]),
    "AGT04": ("Data can reach the outside", ["LLM01", "LLM02"], ["AML.T0051.001", "AML.T0057", "AML.T0024"]),
    "AGT05": ("Untrusted content can drive a write", ["LLM01", "LLM06"], ["AML.T0051.001"]),
    "AGT06": ("Code execution outside a sandbox", ["LLM05", "LLM06"], ["AML.T0053"]),
    "AGT07": ("Tool calls are not logged", ["LLM06"], ["AML.T0053"]),
    "AGT08": ("No spend or call limit", ["LLM10"], ["AML.T0029"]),
}

NOT_COVERED = {
    "LLM03": "Needs a software and model bill of materials and signature checks; this tool reads neither.",
    "LLM04": "Needs access to training and fine-tuning data; a manifest and a prompt do not show it.",
    "LLM08": "Needs the vector store's access rules and ingestion path; only the untrusted-content link is checked (AGT04, AGT05).",
    "LLM09": "Needs ground truth to check answers against; out of scope for a permission and content scan.",
}


def matrix() -> list[dict]:
    rows = []
    for oid, name in OWASP.items():
        prompt = [r.id for r in RULES if oid in r.owasp]
        agent = [k for k, (_t, o, _a) in AGENT_RULES.items() if oid in o]
        atlas = sorted({a for r in RULES if oid in r.owasp for a in r.atlas} | {a for k, (_t, o, aa) in AGENT_RULES.items() if oid in o for a in aa})
        rows.append({"id": oid, "name": name, "prompt_rules": prompt, "agent_rules": agent, "atlas": [{"id": a, "name": ATLAS[a]} for a in atlas],
                     "covered": bool(prompt or agent), "note": NOT_COVERED.get(oid, "")})
    return rows
