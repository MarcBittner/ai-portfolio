"""Model narration with verification: cites must exist in the evidence, commands must pass the allow-list."""
import re

from fleetdesk import gateway
from fleetdesk.actions import check

SYSTEM = (
    "You are an on-call SRE for a vector-database cloud. Use only the evidence tagged [aN] (alerts) and [tN] (log templates). "
    "Reply with exactly two lines, in this form:\nROOT CAUSE: object store returned 503 SlowDown to datanode flushes [a1] [t1]\n"
    "CMD: kubectl --context eks-use1-a -n milvus get pods\n"
    "Cite the real ids from the evidence and use the real cluster name."
)
CITE = re.compile(r"\[([at]\d+)\]")
CMD = re.compile(r"CMD:\s*([^\n]+)", re.IGNORECASE)


def build_prompt(inc: dict, detail: dict) -> str:
    al = "\n".join(f"[{a['id']}] {a['cluster']} {a['component']} {a['name']}" for a in detail["alerts"][:5])
    tm = "\n".join(f"[{t['id']}] x{t['count']} {t['template'][:120]}" for t in detail["templates"] if t["novel"])[:700]
    return (f"{len(inc['alerts'])} alerts on {len(inc['clusters'])} cluster(s), first {inc['clusters'][0]}. "
            f"Likely: {inc['cause_label']}.\n{al}\n{tm}")


def verify(text: str, valid_ids: set[str], valid_clusters: set[str]) -> dict:
    cites = CITE.findall(text)
    bad = sorted({c for c in cites if c not in valid_ids})
    cmds = []
    for m in CMD.finditer(text):
        cmd = m.group(1).strip()
        ok, why = check(cmd)
        ctx = re.search(r"--(?:kube-)?context (\S+)", cmd)
        if ok and ctx and ctx.group(1) not in valid_clusters:
            ok, why = False, "cluster is not part of this incident"
        cmds.append({"command": cmd, "allowed": ok, "why": why})
    if not cites:
        return {"valid": False, "reason": "no evidence ids cited", "cites": [], "commands": cmds}
    if bad:
        return {"valid": False, "reason": f"cited ids not in the evidence: {', '.join(bad)}", "cites": cites, "commands": cmds}
    return {"valid": True, "reason": "all cited ids exist in the evidence", "cites": sorted(set(cites)), "commands": cmds}


def narrate(inc: dict, detail: dict, visitor: str) -> dict:
    try:
        text, tier, label = gateway.chat(SYSTEM, build_prompt(inc, detail), visitor, max_tokens=90)
    except gateway.GatewayError as e:
        return {"ok": False, "error": str(e)}
    ids = {a["id"] for a in detail["alerts"]} | {t["id"] for t in detail["templates"]}
    v = verify(text, ids, set(inc["clusters"]))
    return {"ok": True, "text": text, "tier": tier, "label": label, **v}


def offline_narrative(inc: dict, detail: dict) -> str:
    if inc["suppressed"]:
        return "ROOT CAUSE: none; one flapping warning without a failure signature. IMPACT: below the paging rule. NEXT: keep as a ticket."
    if inc["cause"] == "undetermined":
        return "ROOT CAUSE: not determined; two failure signatures match equally. IMPACT: see burn rates. NEXT: a person reads the logs before any runbook."
    a = " ".join(f"[{x['id']}]" for x in detail["alerts"][:2])
    t = " ".join(f"[{x['id']}]" for x in [x for x in detail["templates"] if x["novel"]][:2])
    b = detail["blast"]
    return (f"ROOT CAUSE: {inc['cause_label']}, root component {detail['root']['root']}, seen in {a} {t}. "
            f"IMPACT: {b['tenants']} tenants on {b['clusters']} cluster(s); rule says {detail['slo']['severity']}. "
            f"NEXT: run the proposed steps below after approval.")
