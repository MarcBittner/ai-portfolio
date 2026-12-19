from __future__ import annotations

import json

from shopline import contract, db


def audit(c, sid: str, kind: str, detail: str) -> None:
    c.execute("INSERT INTO audit (sid, kind, detail) VALUES (%s, %s, %s)", (sid, kind, detail))


def _insert(c, sid: str, device: str, rows: list[dict]) -> tuple[int, int, int]:
    if not rows:
        return 0, 0, 0
    cols = ("seq", "ts", "joint_id", "pass_no", "amps", "volts", "wfs", "travel", "gas_lpm", "schema_version")
    arrays = [[r[k] for r in rows] for k in cols]
    got = c.execute(
        """
        INSERT INTO live_samples (sid, device_id, seq, ts, joint_id, pass_no, amps, volts, wfs, travel,
                                  gas_lpm, schema_version)
        SELECT %s, %s, * FROM unnest(%s::int[], %s::timestamptz[], %s::text[], %s::smallint[],
               %s::real[], %s::real[], %s::real[], %s::real[], %s::real[], %s::smallint[])
        ON CONFLICT (sid, device_id, seq) DO NOTHING RETURNING seq
        """,
        (sid, device, *arrays),
    ).fetchall()
    inserted = {g["seq"] for g in got}
    dupes = len(rows) - len(inserted)
    c.execute(
        "INSERT INTO device_counters (sid, device_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (sid, device)
    )
    cur = c.execute(
        "SELECT high_seq FROM device_counters WHERE sid=%s AND device_id=%s FOR UPDATE", (sid, device)
    ).fetchone()
    high = cur["high_seq"]
    late = sum(1 for s in inserted if s < high)
    new_high = max([high, *inserted])
    c.execute(
        """UPDATE device_counters SET received = received + %s, duplicates = duplicates + %s,
           late = late + %s, high_seq = %s WHERE sid=%s AND device_id=%s""",
        (len(inserted), dupes, late, new_high, sid, device),
    )
    return len(inserted), dupes, late


def ingest(sid: str, payload: dict) -> dict:
    device = str(payload.get("device_id", ""))
    version = payload.get("schema_version")
    samples = payload.get("samples")
    if not device or not isinstance(samples, list) or not isinstance(version, int):
        raise ValueError("body needs device_id, integer schema_version and a samples list")
    with db.conn() as c:
        sess = c.execute("SELECT adapters FROM sessions WHERE sid=%s", (sid,)).fetchone()
        if sess is None:
            raise LookupError("unknown session")
        adapters = sess["adapters"]
        good, bad = [], []
        for s in samples:
            try:
                good.append(contract.validate(s, version, adapters))
            except contract.Reject as r:
                bad.append((s, r))
        accepted, dupes, late = _insert(c, sid, device, good)
        quarantined = 0
        for s, r in bad:
            seq = s.get("seq") if isinstance(s.get("seq"), int) else None
            ins = c.execute(
                """INSERT INTO dead_letter (sid, device_id, seq, payload, reason, code)
                   SELECT %s, %s, %s, %s::jsonb, %s, %s
                   WHERE NOT EXISTS (SELECT 1 FROM dead_letter WHERE sid=%s AND device_id=%s
                                     AND seq IS NOT DISTINCT FROM %s AND status='open' AND code=%s)
                   RETURNING id""",
                (sid, device, seq, json.dumps({**s, "schema_version": version}), r.reason, r.code,
                 sid, device, seq, r.code),
            ).fetchone()
            quarantined += 1 if ins else 0
        return {"accepted": accepted, "duplicates": dupes, "late": late,
                "quarantined": len(bad), "new_dead_letters": quarantined}


def replay_dead_letters(sid: str) -> dict:
    with db.conn() as c:
        sess = c.execute("SELECT adapters FROM sessions WHERE sid=%s", (sid,)).fetchone()
        if sess is None:
            raise LookupError("unknown session")
        rows = c.execute(
            "SELECT id, device_id, payload FROM dead_letter WHERE sid=%s AND status='open' ORDER BY id", (sid,)
        ).fetchall()
        done, still = 0, 0
        by_dev: dict[str, list[tuple[int, dict]]] = {}
        for r in rows:
            payload = dict(r["payload"])
            version = payload.pop("schema_version", 1)
            try:
                clean = contract.validate(payload, version, sess["adapters"])
            except contract.Reject:
                still += 1
                continue
            by_dev.setdefault(r["device_id"], []).append((r["id"], clean))
        for dev, items in by_dev.items():
            _insert(c, sid, dev, [x[1] for x in items])
            c.execute("UPDATE dead_letter SET status='replayed' WHERE id = ANY(%s)", ([x[0] for x in items],))
            done += len(items)
        audit(c, sid, "replay", f"replayed {done} dead-lettered samples, {still} still rejected")
        return {"replayed": done, "still_rejected": still}
