"""Labelled briefs: profile extraction per field, and the harness against the live endpoint.

The briefs and expected values are written by hand, independently of the extractor. This checks the rules on known
phrasings; it does not claim coverage of real customer briefs.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import uvicorn

from . import harness, plan, profile
from .samples import SAMPLES

CASES = [
    {"text": SAMPLES[0]["text"], "pattern": "ai_training", "capacity_tb": 2000, "avg_object_mb": 64, "peak_gbps": 640,
     "features": {"multipart", "ranged_get", "versioning", "bulk_listing"}, "migration": False, "growth_pct": 60},
    {"text": SAMPLES[1]["text"], "pattern": "backup_recovery", "capacity_tb": 3000, "avg_object_mb": 16, "restore_tb": 200, "restore_hours": 48,
     "features": {"object_lock", "lifecycle", "kms_encryption"}, "migration": False, "retention_days": 90},
    {"text": SAMPLES[2]["text"], "pattern": "media_archive", "capacity_tb": 800, "avg_object_mb": 13,
     "features": {"presigned_urls", "ranged_get", "bulk_listing"}, "migration": True},
    {"text": "Our analytics team keeps 40 TB of Parquet files, 128 MB each, queried by Spark with byte range reads. Growth is 25% a year.",
     "pattern": "analytics", "capacity_tb": 40, "avg_object_mb": 128, "features": {"ranged_get"}, "migration": False, "growth_pct": 25},
    {"text": "A generative media platform stores 12 TB of renders, 4 MB each, behind presigned URLs, and wants event notifications on upload.",
     "pattern": "media_archive", "capacity_tb": 12, "avg_object_mb": 4, "features": {"presigned_urls", "event_notifications"}, "migration": False},
    {"text": "Persistent state for our agent runtime is 5 TB of small objects, 2 MB each, with versioning enabled and replication to a second region.",
     "pattern": "ai_training", "capacity_tb": 5, "avg_object_mb": 2, "features": {"versioning", "replication"}, "migration": False},
    {"text": "We are moving from on-premises storage, 150 TB, 8 MB average objects, using boto3, and need a cutover with rollback.",
     "pattern": "app_data", "capacity_tb": 150, "avg_object_mb": 8, "features": set(), "migration": True},
    {"text": "A 2 PB archive of video footage, 25 MB each, 7-day retention is not needed but lifecycle to age out old footage is.",
     "pattern": "media_archive", "capacity_tb": 2000, "avg_object_mb": 25, "features": {"lifecycle"}, "migration": False},
]
SCALAR = ["pattern", "capacity_tb", "avg_object_mb", "peak_gbps", "restore_tb", "restore_hours", "retention_days", "growth_pct", "migration"]
HARNESS_EXPECT = {
    "ai": {"integrity": "pass", "listing": "pass", "delete": "pass", "multipart": "pass", "ranged_get": "pass", "versioning": "fail"},
    "backup": {"integrity": "pass", "listing": "pass", "delete": "pass", "object_lock": "fail", "lifecycle": "fail", "kms_encryption": "fail"},
    "media": {"integrity": "pass", "listing": "pass", "delete": "pass", "presigned_urls": "pass", "ranged_get": "pass"},
}


def _default(field: str):
    return {"restore_tb": 0.0, "restore_hours": 0, "retention_days": 0, "growth_pct": 30, "peak_gbps": 0.0}.get(field)


def extraction() -> dict:
    rows, scalar_ok, scalar_n, tp, fp, fn = [], 0, 0, 0, 0, 0
    for c in CASES:
        got = profile.extract(c["text"])
        for f in SCALAR:
            exp = c.get(f, _default(f))
            if exp is None:
                continue
            ok = getattr(got, f) == exp
            scalar_n += 1
            scalar_ok += ok
            if not ok:
                rows.append({"field": f, "expected": exp, "got": getattr(got, f), "brief": c["text"][:60]})
        g, e = set(got.features), c["features"]
        tp += len(g & e)
        fp += len(g - e)
        fn += len(e - g)
        if g != e:
            rows.append({"field": "features", "expected": sorted(e), "got": sorted(g), "brief": c["text"][:60]})
    return {"cases": len(CASES), "scalar_accuracy": scalar_ok / scalar_n, "feature_precision": tp / (tp + fp) if tp + fp else 1.0,
            "feature_recall": tp / (tp + fn) if tp + fn else 1.0, "misses": rows}


def serve() -> tuple[uvicorn.Server, str]:
    from . import api
    cfg = uvicorn.Config(api.app, host="127.0.0.1", port=0, log_level="error")
    srv = uvicorn.Server(cfg)
    threading.Thread(target=srv.run, daemon=True).start()
    while not srv.started:
        pass
    port = srv.servers[0].sockets[0].getsockname()[1]
    return srv, f"http://127.0.0.1:{port}/s3"


def harness_check(endpoint: str) -> dict:
    out, bad = [], 0
    for s in SAMPLES:
        rows = harness.run(endpoint, profile.extract(s["text"]))
        got = {r["id"]: r["status"] for r in rows}
        exp = HARNESS_EXPECT[s["id"]]
        for k, v in exp.items():
            ok = got.get(k) == v
            bad += not ok
            out.append({"sample": s["id"], "criterion": k, "expected": v, "got": got.get(k, "not run"), "ok": ok})
        extra = set(got) - set(exp)
        bad += len(extra)
        out += [{"sample": s["id"], "criterion": k, "expected": "not planned", "got": got[k], "ok": False} for k in extra]
        _ = plan.verdict(rows)
    return {"rows": out, "mismatches": bad}


def run() -> dict:
    ex = extraction()
    srv, endpoint = serve()
    try:
        hv = harness_check(endpoint)
    finally:
        srv.should_exit = True
    gate = ex["scalar_accuracy"] >= 0.95 and ex["feature_precision"] >= 0.9 and ex["feature_recall"] >= 0.9 and hv["mismatches"] == 0
    return {"extraction": ex, "harness": hv, "gate_pass": gate}


def main() -> int:
    r = run()
    ex, hv = r["extraction"], r["harness"]
    lines = ["# Eval report", "", f"{ex['cases']} hand-labelled briefs; harness run live against the built-in endpoint.", "",
             f"- Scalar field accuracy: {ex['scalar_accuracy']:.1%} (gate 95%)", f"- Feature precision: {ex['feature_precision']:.1%} (gate 90%)",
             f"- Feature recall: {ex['feature_recall']:.1%} (gate 90%)", f"- Harness outcomes matching expectation: {len(hv['rows']) - hv['mismatches']}/{len(hv['rows'])}",
             f"- Gate: {'PASS' if r['gate_pass'] else 'FAIL'}", ""]
    if ex["misses"]:
        lines += ["## Extraction misses", ""] + [f"- {m['field']}: expected {m['expected']}, got {m['got']} ({m['brief']}...)" for m in ex["misses"]] + [""]
    lines += ["## Harness", "", "| sample | criterion | expected | got |", "|---|---|---|---|"] + [
        f"| {x['sample']} | {x['criterion']} | {x['expected']} | {x['got']} |" for x in hv["rows"]]
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:9]))
    return 0 if r["gate_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
