"""Offline checks with known answers: the four seeded weaknesses must be found, each fix must clear the experiment it targets and nothing else may regress."""

from __future__ import annotations

from . import lab, sim

SEEDED = {"pod_kill-session-cache": "cache_second_replica", "az_loss-a": "breaker_session_cache", "pod_kill-hsm-agent": "hsm_second_replica", "partition-onprem-link": "cloud_read_replica+hsm_second_replica"}
UNFIXED = {"latency-credential-store-100", "latency-credential-store-300"}


def run() -> dict:
    rows = {r["id"]: r for r in lab.ranked()}
    violated = {i for i, r in rows.items() if not r["held"]}
    cases = []
    for i, fix in SEEDED.items():
        r = lab.run(i, fix.split("+"))
        cases.append({"case": f"{i} cleared by {fix}", "ok": r["held"] and not rows[i]["held"]})
    cases.append({"case": "no seeded weakness missed, none invented", "ok": violated == set(SEEDED) | UNFIXED})
    allfix = list(sim.FIXES)
    after = {i for i, r in ((x["id"], lab.run(x["id"], allfix)) for x in lab.ranked()) if not r["held"]}
    cases.append({"case": "with every fix only the two latency experiments still violate", "ok": after == UNFIXED})
    g, ng = lab.run("pod_kill-session-cache"), lab.run("pod_kill-session-cache", guard=False)
    cases.append({"case": "abort guard lowers budget spent", "ok": g["budget_spent_pct"] < ng["budget_spent_pct"]})
    cases.append({"case": "healthy baseline holds", "ok": lab.run("pod_kill-vault-api")["held"]})
    return {"passed": sum(c["ok"] for c in cases), "total": len(cases), "cases": cases}
