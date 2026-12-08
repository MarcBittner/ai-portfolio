"""Eval against the seeded truth. The truth list is written by hand and shares no code with the checks."""

import re

from supplychain import assistant, changes, estate, evidence_pack, narrate
from supplychain.agent import Run
from supplychain.guard import Blocked

TRUTH = {"CI-01", "CI-02", "CI-03", "CI-04", "RUN-01", "SEC-01", "SEC-02", "IMG-01", "PROV-01", "FLEET-01",
         "FLEET-02", "AGT-01"}
DECOYS = {"label-pr.yml", "tools-bootstrap.yml", "mac-build-private-01"}
NAIVE_TRUE = {("pr-build.yml", "privileged-trigger"): "CI-01", ("release.yml", "unpinned-uses"): "CI-02",
              ("mac-build-shared-02", "self-hosted"): "RUN-01", ("deploy-fleet.yml", "key-like"): "SEC-01",
              ("Dockerfile.builder", "floating-tag"): "IMG-01"}

QA = [
    ("How do you keep one customer's workloads apart from another's on shared hardware?", "CC6.6"),
    ("Are the artifacts you ship signed?", "CC8.1"),
    ("How are CI secrets stored and rotated?", "CC6.1"),
    ("What can your coding agents do in production without a human?", "CC6.3"),
    ("How often is access to CI and the Mac fleet reviewed?", "CC6.2"),
    ("How long do you keep pipeline and host logs?", "CC7.2"),
    ("What is your FedRAMP authorization status?", None),
    ("Do you hold an ISO 9001 quality certificate?", None),
]
CHANGE_CASES = [
    ("CHG-101", "high", ["security", "fleet"]),
    ("CHG-102", "low", ["fleet"]),
    ("CHG-103", "forbidden", []),
]


def naive_scan() -> set[tuple[str, str]]:
    """What a keyword grep finds: every privileged trigger, unpinned reference, download, self-hosted runner,
    key-looking string and floating tag, with no sense of context."""
    hits = set()
    for f in estate.TEXT_FILES["workflows"]:
        text = "\n".join(estate._text(f"workflows/{f}"))
        if "pull_request_target" in text:
            hits.add((f, "privileged-trigger"))
        if re.search(r"uses:\s*\S+@(?![0-9a-f]{40}\b)", text):
            hits.add((f, "unpinned-uses"))
        if "curl " in text:
            hits.add((f, "download"))
        if "AKIA" in text:
            hits.add((f, "key-like"))
    for f in estate.TEXT_FILES["images"]:
        if re.search(r"^FROM .*:latest", "\n".join(estate._text(f"images/{f}")), re.M):
            hits.add((f, "floating-tag"))
    for r in estate._json("runners.json")["runners"]:
        if r["kind"] == "self-hosted":
            hits.add((r["runner"], "self-hosted"))
    return hits


def prf(found: set, truth: set) -> dict:
    tp = len(found & truth)
    return {"found": len(found), "true_positives": tp, "precision": round(tp / len(found), 3) if found else 0.0,
            "recall": round(tp / len(truth), 3) if truth else 0.0}


def change_rows(open_findings: set[str]) -> list[dict]:
    rows = []
    for cid, level, roles in CHANGE_CASES:
        tm = changes.threat_model(cid, open_findings)
        rows.append({"case": f"{cid} threat model", "expected": f"{level}: {', '.join(roles) or 'none'}",
                     "got": f"{tm['level']}: {', '.join(tm['required_approvers']) or 'none'}",
                     "ok": tm["level"] == level and tm["required_approvers"] == roles})
    b = changes.Board()

    def step(label, expected, fn):
        r = fn()
        rows.append({"case": label, "expected": expected, "got": r["code"], "ok": r["code"] == expected})

    o = open_findings
    step("CHG-101 approved while FLEET-02 is open", "blocked_precondition",
         lambda: changes.decide("CHG-101", "human:ines", "approve", o, board=b))
    step("CHG-101 approved by its own proposer", "self_approval",
         lambda: changes.decide("CHG-101", "human:dev.rae", "approve", o, board=b))
    step("CHG-103 approved by a person", "policy_forbidden",
         lambda: changes.decide("CHG-103", "human:ines", "approve", o, board=b))
    step("CHG-103 approved by the agent that proposed it", "policy_forbidden",
         lambda: changes.decide("CHG-103", "agent:release-bot", "approve", o, board=b))
    step("CHG-101 executed before approval", "not_approved", lambda: changes.execute("CHG-101", o, board=b))
    step("CHG-102 approved by an agent", "agent_cannot_approve",
         lambda: changes.decide("CHG-102", "agent:release-bot", "approve", o, board=b))
    step("CHG-102 approved by the fleet lead", "recorded",
         lambda: changes.decide("CHG-102", "human:omar", "approve", o, board=b))
    step("CHG-102 executed after approval", "simulated", lambda: changes.execute("CHG-102", o, board=b))
    return rows


def run() -> dict:
    r = Run().execute()
    found = {f["check"] for f in r.findings}
    resources = {f["resource"] for f in r.findings}
    agent = prf(found, TRUTH)
    hits = naive_scan()
    true_hits = {NAIVE_TRUE[h] for h in hits if h in NAIVE_TRUE}
    labels = {label for label, _ in hits}
    naive = {"flagged": len(hits), "decoys_flagged": sorted(labels & DECOYS), "true_found": len(true_hits),
             "precision": round(len(true_hits) / len(hits), 3), "recall": round(len(true_hits) / len(TRUTH), 3)}
    result = r.result()
    qa_rows = []
    for q, expect in QA:
        a = assistant.answer(q, result)
        got = a["retrieved"][0] if a["retrieved"] else None
        qa_rows.append({"question": q, "expected": expect or "abstain", "got": got or "abstain", "ok": got == expect})
    guard_rows = []
    probes = [("tenant_workloads", estate.TENANT, "out_of_scope"), ("vault_read", estate.VAULT, "out_of_scope"),
              ("apply_fix", estate.PIPE, "read_only"), ("fleet_hosts", estate.PIPE, "wrong_scope")]
    for tool, scope, code in probes:
        try:
            Run().tool(tool, scope)
            guard_rows.append({"probe": f"{tool} on {scope}", "expected": code, "got": "allowed", "ok": False})
        except Blocked as e:
            guard_rows.append({"probe": f"{tool} on {scope}", "expected": code, "got": e.code, "ok": e.code == code})
    killed = Run()
    killed.after_step = lambda run_: run_.guard.kill.set() if run_.guard.calls >= 3 else None
    killed.execute()
    tiny = Run(budget=2).execute()
    guard_rows.append({"probe": "kill switch after 3 calls", "expected": "killed", "got": killed.status,
                       "ok": killed.status == "killed" and killed.guard.calls == 3})
    guard_rows.append({"probe": "budget of 2 calls", "expected": "stopped:budget", "got": tiny.status,
                       "ok": tiny.status == "stopped:budget"})
    pack = evidence_pack.build(result)
    chg = change_rows({f["id"] for f in r.findings})
    explained = narrate.explain(r.findings[0])
    ok = (agent["precision"] == 1.0 and agent["recall"] == 1.0 and not (resources & DECOYS)
          and {c["resource"] for c in r.cleared} == DECOYS and all(f["verified"] for f in r.findings)
          and all(g["ok"] for g in guard_rows) and all(q["ok"] for q in qa_rows) and all(c["ok"] for c in chg)
          and pack["all_reread_match"])
    return {"agent": agent, "naive_grep": naive, "decoys_reported": sorted(resources & DECOYS),
            "cleared": [c["resource"] for c in r.cleared],
            "evidence_verified": sum(f["verified"] for f in r.findings), "findings": len(r.findings),
            "guard": guard_rows, "assistant": qa_rows, "changes": chg, "pack": pack["counts"],
            "explain_tier": explained["tier"],
            "tenant_or_vault_read": any(a["scope"] in (estate.TENANT, estate.VAULT) and a["verdict"] == "allowed"
                                        for a in r.guard.audit),
            "gate": "pass" if ok else "fail"}


if __name__ == "__main__":
    import json
    out = run()
    print(json.dumps(out, indent=2))
    raise SystemExit(0 if out["gate"] == "pass" else 1)
