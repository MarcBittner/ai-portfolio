"""Model narration with verification: cites must exist in the evidence, commands must pass the allow-list."""
import re

from kubeops import gateway
from kubeops.actions import check

SYSTEM = (
    "You are an on-call SRE assistant. Use only the evidence lines given, each tagged like [e3]. "
    "Reply in 3 short lines: ROOT CAUSE: <one sentence with [eN] cites>. IMPACT: <one sentence>. "
    "NEXT: <one safe step>. Optionally add one line 'CMD: <kubectl|git|argocd command>'. Never invent ids."
)
CITE = re.compile(r"\[(e\d+)\]")


def build_prompt(inc, items, cause_label: str, culprit: str | None) -> str:
    ev = "\n".join(f"[{i['id']}] ({i['kind']}) {i['text']}" for i in items if i["kind"] != "change" or i["id"] == culprit)
    return (f"Alert: SLO burn on {inc.service} ({inc.cluster}). Computed cause: {cause_label}.\n"
            f"Evidence:\n{ev}\nWrite the answer.")


def verify(text: str, valid_ids: set[str]) -> dict:
    cites = CITE.findall(text)
    bad = sorted({c for c in cites if c not in valid_ids})
    cmds = []
    for line in text.splitlines():
        if line.strip().upper().startswith("CMD:"):
            cmd = line.split(":", 1)[1].strip()
            ok, why = check(cmd)
            cmds.append({"command": cmd, "allowed": ok, "why": why})
    if not cites:
        return {"valid": False, "reason": "no evidence ids cited", "cites": [], "commands": cmds}
    if bad:
        return {"valid": False, "reason": f"cited ids not in the evidence: {', '.join(bad)}", "cites": cites, "commands": cmds}
    return {"valid": True, "reason": "all cited ids exist in the evidence", "cites": sorted(set(cites)), "commands": cmds}


def narrate(inc, items, cause_label, culprit, visitor) -> dict:
    try:
        text, tier, label = gateway.chat(SYSTEM, build_prompt(inc, items, cause_label, culprit), visitor, max_tokens=220)
    except gateway.GatewayError as e:
        return {"ok": False, "error": str(e)}
    v = verify(text, {i["id"] for i in items})
    return {"ok": True, "text": text, "tier": tier, "label": label, **v}


def offline_narrative(cause: str, cause_label: str, culprit: str | None, hits: list[str], sev: str) -> str:
    cites = " ".join(f"[{h}]" for h in hits[:3])
    if cause == "undetermined":
        return "ROOT CAUSE: not determined; the evidence does not support one. IMPACT: below the paging rule. NEXT: gather more signal before acting."
    trig = f" triggered by change [{culprit}]" if culprit else " with no change in the window"
    return f"ROOT CAUSE: {cause_label}{trig}, seen in {cites}. IMPACT: burn-rate rule says {sev}. NEXT: run the proposed steps below after approval."
