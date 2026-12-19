from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime

import numpy as np

from shopline import contract, db, features, ingest, model

SAMPLE = {"seq": 1, "ts": "2026-12-19T10:00:00+00:00", "joint_id": "L-W-01-001", "pass_no": 1,
          "amps": 220.0, "volts": 24.0, "wfs": 150.0, "travel": 5.0, "gas_lpm": 16.0}


def run() -> list[dict]:
    sid = "selfcheck-" + uuid.uuid4().hex[:10]
    db.q("INSERT INTO sessions (sid, sim_now) VALUES (%s, %s)", (sid, datetime.now(UTC)))
    checks = []

    def check(name, fn):
        t0 = time.perf_counter()
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"raised {type(e).__name__}: {e}"
        checks.append({"name": name, "passed": bool(ok), "detail": detail,
                       "ms": round((time.perf_counter() - t0) * 1000, 1)})

    def idempotent():
        body = {"device_id": "W-01", "schema_version": 1,
                "samples": [{**SAMPLE, "seq": i} for i in range(1, 6)]}
        a, b = ingest.ingest(sid, body), ingest.ingest(sid, body)
        n = db.one("SELECT count(*) AS n FROM live_samples WHERE sid=%s", (sid,))["n"]
        return a["accepted"] == 5 and b["accepted"] == 0 and b["duplicates"] == 5 and n == 5, \
            f"first send accepted {a['accepted']}, replay accepted {b['accepted']} and counted {b['duplicates']} duplicates; table holds {n} rows"

    def out_of_order():
        r = ingest.ingest(sid, {"device_id": "W-01", "schema_version": 1, "samples": [{**SAMPLE, "seq": 0}]})
        return r["accepted"] == 1 and r["late"] == 1, f"a sample with seq 0 arriving after seq 5 was kept and counted late ({r['late']})"

    def unknown_field():
        r = ingest.ingest(sid, {"device_id": "W-01", "schema_version": 1,
                                "samples": [{**SAMPLE, "seq": 50, "gas_cfh": 30.0}]})
        d = db.one("SELECT reason FROM dead_letter WHERE sid=%s AND seq=50", (sid,))
        return r["accepted"] == 0 and d is not None, f"rejected with: {d['reason'] if d else 'nothing stored'}"

    def physical_range():
        r = ingest.ingest(sid, {"device_id": "W-01", "schema_version": 1,
                                "samples": [{**SAMPLE, "seq": 51, "amps": 9999.0}]})
        return r["quarantined"] == 1, "9999 A is quarantined, not stored"

    def cfh():
        row = contract.validate({k: v for k, v in SAMPLE.items() if k != "gas_lpm"} | {"gas_cfh": 100.0}, 2,
                                [contract.ADAPTER_GAS])
        return abs(row["gas_lpm"] - 47.1947) < 1e-3, f"100 cfh converts to {row['gas_lpm']} L/min (1 cfh = 0.471947 L/min)"

    def replay():
        ingest.ingest(sid, {"device_id": "W-06", "schema_version": 2,
                            "samples": [{k: v for k, v in SAMPLE.items() if k != "gas_lpm"} | {"seq": 90, "gas_cfh": 34.0}]})
        db.q("UPDATE sessions SET adapters='[\"gas_cfh_to_lpm\"]' WHERE sid=%s", (sid,))
        r = ingest.replay_dead_letters(sid)
        n = db.one("SELECT count(*) AS n FROM live_samples WHERE sid=%s AND device_id='W-06'", (sid,))["n"]
        return r["replayed"] >= 1 and n == 1, f"after registering the adapter, {r['replayed']} dead letters replayed into the table"

    def reproducible():
        a, b = features.labelled_frame(), features.labelled_frame()
        ha, hb = features.dataset_hash(a), features.dataset_hash(b)
        return ha == hb, f"two builds hash to the same value ({ha[:12]})"

    def split():
        fr = features.labelled_frame()
        tr, te = features.split(fr, "by_job")
        o = features.job_overlap(fr, tr, te)
        return o == 0 and te.sum() > 100, f"{int(tr.sum())} train / {int(te.sum())} test joints, {o} jobs on both sides"

    def auc():
        y = np.array([0, 0, 1, 1, 1, 0])
        s = np.array([0.1, 0.35, 0.35, 0.8, 0.8, 0.2])
        got = model.auc(y, s)
        return abs(got - 8.5 / 9) < 1e-9, f"AUC on a hand-worked case with ties is {got:.4f} (expected {8.5 / 9:.4f})"

    for name, fn in [
        ("Replaying a batch changes nothing (idempotent ingest)", idempotent),
        ("A late, out-of-order sample is kept and counted", out_of_order),
        ("A field outside the data contract is rejected with a reason", unknown_field),
        ("A reading outside the physical range is quarantined", physical_range),
        ("Cubic feet per hour converts to litres per minute exactly", cfh),
        ("Registering an adapter lets the dead-letter queue replay", replay),
        ("The dataset build is reproducible (same hash twice)", reproducible),
        ("The train and test split never shares a job", split),
        ("The AUC code matches a hand-worked case", auc),
    ]:
        check(name, fn)
    db.q("DELETE FROM sessions WHERE sid=%s", (sid,))
    return checks

