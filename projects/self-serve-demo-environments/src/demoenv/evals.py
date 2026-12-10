"""Labelled call notes scored against the offline matcher. Run: python -m demoenv.evals"""

from __future__ import annotations

from .assist import pick_rules

CASES = [
    ("Platform team has too many clusters, one per squad, and the bill keeps growing", "shared-nodes"),
    ("They want each product group to feel like it owns a cluster without us building one", "shared-nodes"),
    ("A bank. Compliance will not let two business units share a kernel", "private-nodes"),
    ("Healthcare customer needs dedicated nodes for patient workloads", "private-nodes"),
    ("Their nodes sit idle overnight and they pay for all of them", "auto-nodes"),
    ("Traffic spikes at 9am and capacity has to follow it", "auto-nodes"),
    ("Data scientists keep asking for privileged containers and security says no", "runtime-isolation"),
    ("They run untrusted customer code and fear a breakout to the host", "runtime-isolation"),
    ("Two hundred new physical servers arrive next month and provisioning takes days", "bare-metal"),
    ("They use Redfish and want to go from racked to Ready", "bare-metal"),
    ("Auditors asked who has access to which cluster and nobody could answer", "multi-cluster-sso"),
    ("They want Okta sign-in across every region", "multi-cluster-sso"),
    ("Developers wait a week on a ticket to get an environment", "gitops-golden-path"),
    ("They are all-in on Argo CD and want an environment per pull request", "gitops-golden-path"),
    ("AI cloud provider, GPUs are half idle", "gpu-inference"),
    ("They serve models and want several customers on one accelerator card", "gpu-inference"),
    ("Can you send the invoice again", None),
    ("They asked about our holiday schedule", None),
]
FLOOR = 0.75


def run() -> dict:
    rows = []
    for text, want in CASES:
        got = pick_rules(text)
        ok = (not got) if want is None else want in got
        rows.append({"notes": text, "want": want or "nothing", "got": got or ["nothing"], "ok": ok})
    classes: dict[str, list[int]] = {}
    for r in rows:
        c = classes.setdefault(r["want"], [0, 0])
        c[0] += r["ok"]
        c[1] += 1
    passed = sum(r["ok"] for r in rows)
    return {"rows": rows, "per_class": {k: f"{a}/{b}" for k, (a, b) in classes.items()}, "passed": passed, "total": len(rows),
            "floor": FLOOR, "gate": passed / len(rows) >= FLOOR}


if __name__ == "__main__":
    out = run()
    for r in out["rows"]:
        print("ok  " if r["ok"] else "MISS", r["want"], "<-", r["notes"])
    print(f"{out['passed']}/{out['total']} (gate {'pass' if out['gate'] else 'FAIL'}, floor {out['floor']:.0%})")
    raise SystemExit(0 if out["gate"] else 1)
