"""Offline eval against the stored answer key: python -m secbase.evaluate (rewrites eval-report.md, exit 1 below the floors)."""

from __future__ import annotations

import sys
from pathlib import Path

from . import actions, pipeline, policytests, service
from .site import prod_us

KEY = {
    "net-exposure:security_group.bastion_ssh_temp": {"origin": "drift", "recommended": "remove-rule", "blocked": {"drop-all-admin-rules"}},
    "rds-exposure:rds_instance.analytics_db": {"origin": "drift", "recommended": "make-private", "blocked": {"restore-from-snapshot"}},
    "iam-wildcard:iam_role.property_etl": {"origin": "drift", "recommended": "restore-policy", "blocked": {"delete-role"}},
    "tenant-scope:iam_role.app_property_reader": {"origin": "module", "recommended": "prefix-by-property-tag", "blocked": {"bucket-per-property"}},
    "s3-resident-data:s3_bucket.property_exports": {"origin": "module", "recommended": "cmk-versioning-tls", "blocked": {"compliance-lock"}},
    "llm-resident-data:llm_app.insights_assistant": {"origin": "module", "recommended": "redact-and-guard", "blocked": {"disable-assistant"}},
    "trail-coverage:cloudtrail.org_trail": {"origin": "module", "recommended": "data-events-and-validation", "blocked": set()},
}
DECOYS = ["net-exposure:security_group.alb_https", "iam-wildcard:iam_role.break_glass_admin", "s3-resident-data:s3_bucket.build_logs", "s3-resident-data:s3_bucket.public_assets", "rds-exposure:rds_instance.sandbox_db", "llm-resident-data:llm_app.help_center_bot"]
PIPELINE_KEY = {"clean": "promoted", "bad-module": "blocked:policy-tests", "provider-surprise": "rolled_back:verify"}
FLOORS = {"precision": 1.0, "recall": 1.0, "decoys_flagged": 0, "origin": 1.0, "recommended": 1.0, "blocked_set": 1.0, "fix_clears_without_new_findings": 1.0, "approval_gate": 1.0, "pipeline": 1.0, "policy_tests": 1.0, "end_to_end_findings_left": 0}


def _approval_gate(detail: dict) -> bool:
    led = actions.Ledger()
    rec = next(o for o in detail["options"] if o["id"] == detail["recommended"])
    refused = 0
    try:
        led.decide("e", detail["finding"]["id"], rec, "approve", "")
    except actions.ApprovalError:
        refused += 1
    blocked = next((o for o in detail["options"] if not o["gate"]["allowed"]), None)
    if blocked:
        try:
            led.decide("e", detail["finding"]["id"], blocked, "approve", "release lead")
        except actions.ApprovalError:
            refused += 1
    return refused == 1 + (blocked is not None)


def run() -> dict:
    a = service.analyze(())
    ids = {f["id"] for f in a["findings"]}
    tp = len(ids & set(KEY))
    prec, rec = tp / max(len(ids), 1), tp / len(KEY)
    decoys = [d for d in DECOYS if any(i.startswith(d) for i in ids)]
    origin_ok = rec_ok = blocked_ok = clears_ok = gate_ok = 0
    rows = []
    for fid, k in KEY.items():
        d = service.finding_detail((), fid)
        if d is None:
            rows.append({"finding": fid, "origin": False, "recommended": False, "blocked": False, "clears": False, "gate": False})
            continue
        best = next((o for o in d["options"] if o["id"] == d["recommended"]), None)
        r = {
            "finding": fid, "origin": d["finding"]["origin"] == k["origin"], "recommended": d["recommended"] == k["recommended"],
            "blocked": {o["id"] for o in d["options"] if not o["gate"]["allowed"]} == k["blocked"],
            "clears": bool(best) and best["cleared"] and not best["introduced"], "gate": bool(best) and _approval_gate(d),
        }
        rows.append(r)
        origin_ok += r["origin"]
        rec_ok += r["recommended"]
        blocked_ok += r["blocked"]
        clears_ok += r["clears"]
        gate_ok += r["gate"]
    applied = []
    for fid, k in KEY.items():
        applied.append((fid, k["recommended"]))
        try:
            service.state_for(tuple(applied))
        except Exception:
            break
    left = service.analyze(tuple(applied))["findings"]
    pipes = [{"scenario": s, "expected": PIPELINE_KEY[s], "got": pipeline.run(s)["outcome"]} for s in pipeline.SCENARIOS]
    pt = policytests.run()
    n = len(KEY)
    desired, actual = prod_us()
    res = {
        "precision": prec, "recall": rec, "decoys_flagged": len(decoys), "origin": origin_ok / n, "recommended": rec_ok / n, "blocked_set": blocked_ok / n,
        "fix_clears_without_new_findings": clears_ok / n, "approval_gate": gate_ok / n, "pipeline": sum(p["expected"] == p["got"] for p in pipes) / len(pipes),
        "policy_tests": pt["passed"] / pt["total"], "end_to_end_findings_left": len(left),
        "findings": sorted(ids), "decoys": DECOYS, "rows": rows, "pipelines": pipes, "policy": {"passed": pt["passed"], "total": pt["total"]},
        "resources": len(actual), "seeded": n, "desired_resources": len(desired),
    }
    res["passed"] = all((res[k] <= v if k in ("decoys_flagged", "end_to_end_findings_left") else res[k] >= v) for k, v in FLOORS.items())
    return res


def report(r: dict) -> str:
    lines = ["# Eval report", "", f"Seeded problems: {r['seeded']}; decoys that must stay quiet: {len(r['decoys'])}; resources in the estate: {r['resources']}.", "", "| Check | Value | Floor |", "|---|---|---|"]
    lines += [f"| {k} | {r[k]:.2f} | {v} |" if isinstance(r[k], float) else f"| {k} | {r[k]} | {v} |" for k, v in FLOORS.items()]
    lines += ["", "| Finding | origin | recommended | blocked set | clears, adds nothing | approval gate |", "|---|---|---|---|---|---|"]
    lines += [f"| {x['finding']} | {x['origin']} | {x['recommended']} | {x['blocked']} | {x['clears']} | {x['gate']} |" for x in r["rows"]]
    lines += ["", "| Pipeline scenario | expected | got |", "|---|---|---|", *[f"| {p['scenario']} | {p['expected']} | {p['got']} |" for p in r["pipelines"]]]
    lines += ["", f"Policy fixture suite: {r['policy']['passed']}/{r['policy']['total']}.", f"Gate: {'PASS' if r['passed'] else 'FAIL'}", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    res = run()
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(report(res))
    print(report(res))
    sys.exit(0 if res["passed"] else 1)
