"""Device -> intake -> image store -> queue -> analysis -> warehouse -> care alert -> care record."""

import hashlib
import json
import random
from pathlib import Path

from psycopg.types.json import Jsonb

from . import contracts, rules

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()
COMMUNITIES = {"MC": "Maple Court", "HH": "Harbor House", "JR": "Juniper Ridge"}
ROOMS = 8
TICK = 15
OUTAGE_COMMUNITY, CANARY_COMMUNITY = "HH", "JR"
STABLE, CANDIDATE = "2.4.1", "2.5.0"
EHR_MAX_ATTEMPTS = 3
OFFLINE_AFTER = 30


def reset(db) -> None:
    db.execute(SCHEMA)
    db.execute("INSERT INTO system VALUES (1, 6 * 60, false, false, 0, 0, %s)", (f"Fleet on {STABLE}",))
    for code in COMMUNITIES:
        for n in range(1, ROOMS + 1):
            # One resident starts overdue so the no-bowel-movement rule has something to find.
            last_bowel = 6 * 60 - (80 * 60 if (code, n) == ("MC", 7) else 8 * 60)
            db.execute(
                "INSERT INTO device VALUES (%s, %s, %s, %s, %s, 1, %s)",
                (f"{code}-{100 + n}", code, 100 + n, STABLE, 6 * 60, last_bowel),
            )


def system(db) -> dict:
    return db.execute("SELECT * FROM system").fetchone()


def note(db, stage: str, message: str, trace: str | None = None) -> None:
    db.execute(
        "INSERT INTO log (minute, trace, stage, message) VALUES ((SELECT minute FROM system), %s, %s, %s)",
        (trace, stage, message),
    )


def _planned(minute: int, ids: list[str]) -> dict[str, dict]:
    """Which seats are used this tick, and what they see. Deterministic so every visitor gets the same story."""
    tick = (minute - 6 * 60) // TICK
    hour, part = divmod(tick - 1, 4)
    rng = random.Random(minute)
    plan = {}
    for device_id in rng.sample(ids, 7):
        plan[device_id] = {
            "specific_gravity": round(rng.uniform(1.008, 1.022), 3),
            "blood_index": round(rng.uniform(0.0, 0.15), 2),
            "turbidity": round(rng.uniform(0.05, 0.35), 2),
            "bowel": rng.random() < 0.3,
        }

    def scripted(index: int, **values):
        base = {"specific_gravity": 1.015, "blood_index": 0.05, "turbidity": 0.2, "bowel": False}
        plan[ids[index % len(ids)]] = base | values

    if part == 0:
        scripted(19 + 5 * hour, blood_index=0.82, bowel=True)
    if part < 3:
        scripted(9 + 5 * hour, specific_gravity=1.031)
    if part < 2:
        scripted(2 + 7 * hour, turbidity=0.86)
    return plan


def intake(db, device_id: str, seq: int, captured: int, features: dict, image: bytes, sha256: str, signature: str):
    """Returns "accepted" or "duplicate"; raises Rejected. The device keeps anything that is not acknowledged."""
    import hmac

    if not hmac.compare_digest(signature, contracts.sign(device_id, seq, sha256)):
        raise contracts.Rejected("bad device signature")
    if not db.execute("SELECT 1 FROM device WHERE id = %s", (device_id,)).fetchone():
        raise contracts.Rejected("unknown device")
    if hashlib.sha256(image).hexdigest() != sha256:
        raise contracts.Rejected("image does not match its checksum")
    clean = contracts.clean_features(features)
    trace = f"{device_id}#{seq}"
    key = f"scans/{device_id}/{seq:06d}.png"
    now = system(db)["minute"]
    fresh = db.execute(
        "INSERT INTO ingest VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING 1",
        (device_id, seq, now, sha256, key),
    ).fetchone()
    if not fresh:
        db.execute("UPDATE system SET duplicates = duplicates + 1")
        note(db, "intake", "Duplicate upload ignored: same device and sequence number", trace)
        return "duplicate"
    db.execute("INSERT INTO image VALUES (%s, %s)", (key, image))
    body = {"scan_id": trace, "device_id": device_id, "captured": captured, "image_key": key, "features": clean}
    db.execute("INSERT INTO queue (body) VALUES (%s)", (Jsonb(body),))
    note(db, "intake", f"Accepted: checksum and signature match, image stored at {key}, message queued", trace)
    return "accepted"


def _upload(db, device: dict, flaky: bool) -> None:
    held = db.execute("SELECT * FROM device_buffer WHERE device_id = %s ORDER BY seq", (device["id"],)).fetchall()
    for item in held:
        image = contracts.scan_image(item["features"])
        digest = hashlib.sha256(image).hexdigest()
        if device["firmware"] == CANDIDATE:
            image = image[: len(image) // 2]
        args = (db, device["id"], item["seq"], item["captured"], item["features"], image, digest,
                contracts.sign(device["id"], item["seq"], digest))
        try:
            intake(*args)
            if flaky:
                intake(*args)
        except contracts.Rejected as why:
            db.execute("UPDATE system SET rejected = rejected + 1")
            note(db, "intake", f"Rejected ({why}). The seat keeps its copy", f"{device['id']}#{item['seq']}")
            continue
        db.execute("DELETE FROM device_buffer WHERE device_id = %s AND seq = %s", (device["id"], item["seq"]))


def _raise_alert(db, device_id: str, signal: str, evidence: str, scan_id: str | None, captured: int) -> None:
    open_alert = db.execute(
        "SELECT 1 FROM care_alert WHERE device_id = %s AND signal = %s AND NOT acked", (device_id, signal)
    ).fetchone()
    if open_alert:
        return
    now = system(db)["minute"]
    alert_id = db.execute(
        "INSERT INTO care_alert (device_id, signal, evidence, scan_id, raised, captured) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
        (device_id, signal, evidence, scan_id, now, captured),
    ).fetchone()["id"]
    device = db.execute("SELECT * FROM device WHERE id = %s", (device_id,)).fetchone()
    key = f"care-alert-{alert_id}"
    resource = {
        "resourceType": "Observation",
        "identifier": [{"system": "urn:scanpipe:alert", "value": key}],
        "status": "preliminary",
        "code": {"text": rules.SIGNALS[signal]},
        "subject": {"display": f"{COMMUNITIES[device['community']]} room {device['room']}"},
        "note": [{"text": evidence}],
    }
    db.execute(
        "INSERT INTO ehr_outbox VALUES (%s, %s, 'pending', 0, %s, %s, NULL)", (alert_id, key, now, Jsonb(resource))
    )
    note(db, "alert", f"Care alert: {rules.SIGNALS[signal]} ({evidence})", scan_id or key)


def work_queue(db) -> None:
    now = system(db)["minute"]
    for message in db.execute("SELECT * FROM queue ORDER BY id").fetchall():
        body, features = message["body"], message["body"]["features"]
        device = db.execute("SELECT * FROM device WHERE id = %s", (body["device_id"],)).fetchone()
        db.execute(
            "INSERT INTO scan VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (body["scan_id"], device["id"], body["captured"], now, Jsonb(features), body["image_key"]),
        )
        db.execute(
            "INSERT INTO warehouse.scans VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (body["scan_id"], device["community"], device["room"], body["captured"], features["specific_gravity"],
             features["blood_index"], features["turbidity"], body["image_key"], device["firmware"]),
        )
        note(db, "analysis", "Scan analysed and merged into the warehouse table", body["scan_id"])
        if features["bowel"]:
            db.execute(
                "UPDATE device SET last_bowel_minute = GREATEST(last_bowel_minute, %s) WHERE id = %s",
                (body["captured"], device["id"]),
            )
        recent = db.execute(
            "SELECT features FROM scan WHERE device_id = %s AND captured > %s ORDER BY captured, id",
            (device["id"], body["captured"] - 24 * 60),
        ).fetchall()
        for signal, evidence in rules.from_scans([r["features"] for r in recent]):
            _raise_alert(db, device["id"], signal, evidence, body["scan_id"], body["captured"])
        db.execute("DELETE FROM queue WHERE id = %s", (message["id"],))


def _ehr_post(db, key: str, resource: dict, broken: bool, alert_id: int) -> None:
    """The stand-in care-record system. When broken it either refuses, or saves and then times out."""
    if broken and alert_id % 2:
        raise ConnectionError("503 Service Unavailable")
    db.execute("INSERT INTO ehr_record VALUES (%s, %s) ON CONFLICT DO NOTHING", (key, Jsonb(resource)))
    if broken:
        raise TimeoutError("timed out after the record was saved")


def deliver(db) -> None:
    state = system(db)
    due = db.execute(
        "SELECT * FROM ehr_outbox WHERE status = 'pending' AND next_minute <= %s ORDER BY alert_id", (state["minute"],)
    ).fetchall()
    for row in due:
        attempts = row["attempts"] + 1
        status, error = "delivered", None
        try:
            _ehr_post(db, row["key"], row["resource"], state["ehr_broken"], row["alert_id"])
        except OSError as exc:
            status, error = ("dead" if attempts >= EHR_MAX_ATTEMPTS else "pending"), str(exc)
        db.execute(
            "UPDATE ehr_outbox SET status = %s, attempts = %s, next_minute = %s, last_error = %s WHERE alert_id = %s",
            (status, attempts, state["minute"] + 2**attempts, error, row["alert_id"]),
        )
        trace = db.execute("SELECT scan_id FROM care_alert WHERE id = %s", (row["alert_id"],)).fetchone()["scan_id"]
        outcome = "delivered" if status == "delivered" else f"failed: {error}" + (
            ". Moved to dead letter" if status == "dead" else ". Will retry"
        )
        note(db, "care record", f"Attempt {attempts} with idempotency key {row['key']} {outcome}", trace or row["key"])


def _incident(db, key: str, firing: bool, severity: str = "", title: str = "", runbook: str = "") -> None:
    current = db.execute("SELECT * FROM incident WHERE key = %s AND resolved IS NULL", (key,)).fetchone()
    now = system(db)["minute"]
    if firing and not current:
        db.execute(
            "INSERT INTO incident (key, severity, title, runbook, opened) VALUES (%s, %s, %s, %s, %s)",
            (key, severity, title, runbook, now),
        )
        note(db, "on-call", f"{severity} opened: {title}", key)
    elif current and not firing:
        db.execute("UPDATE incident SET resolved = %s WHERE id = %s", (now, current["id"]))
        note(db, "on-call", f"Resolved: {current['title']}", key)


def health_checks(db) -> None:
    now = system(db)["minute"]
    for code, name in COMMUNITIES.items():
        silent = db.execute(
            "SELECT count(*) AS n FROM device WHERE community = %s AND last_seen <= %s", (code, now - OFFLINE_AFTER)
        ).fetchone()["n"]
        _incident(
            db, f"offline-{code}", silent > 0, "SEV2", f"{silent} seats silent at {name}",
            "All seats on one network: call the site about Wi-Fi. Do not reboot seats; they keep scans until "
            "the cloud acknowledges them.",
        )
    dead = db.execute("SELECT count(*) AS n FROM ehr_outbox WHERE status = 'dead'").fetchone()["n"]
    _incident(
        db, "ehr-dead-letter", dead > 0, "SEV2", "Care alerts are not reaching the care record",
        "Care staff still see alerts here. Once the partner API answers, replay dead letters; the same "
        "idempotency keys make replay safe.",
    )
    for row in db.execute("SELECT * FROM device WHERE last_bowel_minute <= %s",
                          (now - rules.CONSTIPATION_MINUTES,)).fetchall():
        hours = (now - row["last_bowel_minute"]) // 60
        _raise_alert(db, row["id"], "constipation", f"no bowel movement recorded for {hours} h", None, now)


def _gate_release(db, rejected_before: int) -> None:
    canary = db.execute("SELECT count(*) AS n FROM device WHERE firmware = %s", (CANDIDATE,)).fetchone()["n"]
    failed = system(db)["rejected"] - rejected_before
    if not canary or not failed:
        return
    db.execute("UPDATE device SET firmware = %s WHERE firmware = %s", (STABLE, CANDIDATE))
    db.execute(
        "UPDATE system SET release_note = %s",
        (f"{CANDIDATE} rolled back after {failed} bad uploads in the canary; fleet on {STABLE}",),
    )
    _incident(
        db, "bad-release", True, "SEV1", f"Firmware {CANDIDATE} sends corrupt images (canary rolled back)",
        "Rollback is automatic. Seats kept the rejected scans and resend them on the old firmware. Compare "
        "uploaded size with captured size before shipping a fix.",
    )


def advance(db, minutes: int) -> None:
    for _ in range(minutes // TICK):
        db.execute("UPDATE system SET minute = minute + %s", (TICK,))
        state = system(db)
        rejected_before = state["rejected"]
        devices = db.execute("SELECT * FROM device ORDER BY id").fetchall()
        plan = _planned(state["minute"], [d["id"] for d in devices])
        for device in devices:
            if device["id"] in plan:
                db.execute(
                    "INSERT INTO device_buffer VALUES (%s, %s, %s, %s)",
                    (device["id"], device["next_seq"], state["minute"], Jsonb(plan[device["id"]])),
                )
                db.execute("UPDATE device SET next_seq = next_seq + 1 WHERE id = %s", (device["id"],))
            if state["wifi_down"] and device["community"] == OUTAGE_COMMUNITY:
                continue
            flaky = device["last_seen"] < state["minute"] - TICK
            db.execute("UPDATE device SET last_seen = %s WHERE id = %s", (state["minute"], device["id"]))
            _upload(db, device, flaky)
        work_queue(db)
        deliver(db)
        health_checks(db)
        _gate_release(db, rejected_before)
        bad = db.execute("SELECT 1 FROM incident WHERE key = 'bad-release' AND resolved IS NULL").fetchone()
        if bad and system(db)["rejected"] == rejected_before:
            _incident(db, "bad-release", False)


def start_release(db) -> None:
    db.execute("UPDATE device SET firmware = %s WHERE community = %s", (CANDIDATE, CANARY_COMMUNITY))
    text = f"{CANDIDATE} on the canary ({COMMUNITIES[CANARY_COMMUNITY]}); gate checks upload failures"
    db.execute("UPDATE system SET release_note = %s", (text,))
    note(db, "release", text)


def set_wifi(db, down: bool) -> None:
    db.execute("UPDATE system SET wifi_down = %s", (down,))
    note(db, "fleet", f"Wi-Fi at {COMMUNITIES[OUTAGE_COMMUNITY]} {'cut' if down else 'restored'}")


def set_ehr(db, broken: bool) -> None:
    db.execute("UPDATE system SET ehr_broken = %s", (broken,))
    note(db, "care record", f"Partner API {'started failing' if broken else 'recovered'}")


def replay(db) -> int:
    n = db.execute(
        "UPDATE ehr_outbox SET status = 'pending', attempts = 0, next_minute = 0 WHERE status = 'dead'"
    ).rowcount
    note(db, "on-call", f"Replayed {n} dead-lettered care alerts")
    deliver(db)
    health_checks(db)
    return n


def clock(minute: int) -> str:
    day, rest = divmod(minute, 24 * 60)
    return f"day {day + 1} {rest // 60:02d}:{rest % 60:02d}"


def state(db) -> dict:
    now = system(db)

    def one(sql: str, *args):
        return db.execute(sql, args).fetchone()["n"]

    devices = db.execute("SELECT * FROM device ORDER BY community, room").fetchall()
    buffered = {r["device_id"]: r["n"] for r in db.execute(
        "SELECT device_id, count(*) AS n FROM device_buffer GROUP BY device_id").fetchall()}
    alerts = db.execute(
        "SELECT a.*, o.status, o.attempts, o.last_error, d.community, d.room FROM care_alert a "
        "JOIN ehr_outbox o ON o.alert_id = a.id JOIN device d ON d.id = a.device_id ORDER BY a.acked, a.id DESC LIMIT 60"
    ).fetchall()
    accepted = one("SELECT count(*) AS n FROM ingest")
    attempts = accepted + now["rejected"]
    return {
        "clock": clock(now["minute"]),
        "wifi_down": now["wifi_down"],
        "ehr_broken": now["ehr_broken"],
        "release": now["release_note"],
        "chain": [
            {"stage": "Held on seats", "value": sum(buffered.values())},
            {"stage": "Uploads accepted", "value": accepted},
            {"stage": "Duplicates ignored", "value": now["duplicates"]},
            {"stage": "Uploads rejected", "value": now["rejected"]},
            {"stage": "Warehouse rows", "value": one("SELECT count(*) AS n FROM warehouse.scans")},
            {"stage": "Care alerts", "value": one("SELECT count(*) AS n FROM care_alert")},
            {"stage": "In care record", "value": one("SELECT count(*) AS n FROM ehr_record")},
            {"stage": "Dead letters", "value": one("SELECT count(*) AS n FROM ehr_outbox WHERE status = 'dead'")},
        ],
        "slo": {
            "seats_reporting": one("SELECT count(*) AS n FROM device WHERE last_seen > %s",
                                   now["minute"] - OFFLINE_AFTER),
            "seats": len(devices),
            "upload_success_pct": round(100 * accepted / attempts, 1) if attempts else 100.0,
            "worst_scan_to_alert_min": one("SELECT coalesce(max(raised - captured), 0) AS n FROM care_alert"),
        },
        "incidents": [
            r | {"opened": clock(r["opened"]), "resolved": clock(r["resolved"]) if r["resolved"] is not None else None}
            for r in db.execute("SELECT * FROM incident ORDER BY resolved IS NOT NULL, id DESC LIMIT 20").fetchall()
        ],
        "alerts": [
            a | {"label": rules.SIGNALS[a["signal"]], "community": COMMUNITIES[a["community"]],
                 "raised": clock(a["raised"])}
            for a in alerts
        ],
        "devices": [
            {"id": d["id"], "community": COMMUNITIES[d["community"]], "room": d["room"], "firmware": d["firmware"],
             "last_seen": clock(d["last_seen"]), "online": d["last_seen"] > now["minute"] - OFFLINE_AFTER,
             "held": buffered.get(d["id"], 0)}
            for d in devices
        ],
        "log": [r | {"minute": clock(r["minute"])} for r in db.execute(
            "SELECT * FROM log WHERE stage IN ('on-call','alert','release','fleet','care record') ORDER BY id DESC LIMIT 40"
        ).fetchall()],
    }


def trace(db, alert_id: int) -> dict | None:
    row = db.execute(
        "SELECT a.id, a.scan_id, o.key, o.status, o.resource FROM care_alert a "
        "JOIN ehr_outbox o ON o.alert_id = a.id WHERE a.id = %s", (alert_id,)
    ).fetchone()
    if not row:
        return None
    ids = [i for i in (row["scan_id"], row["key"]) if i]
    steps = db.execute("SELECT minute, stage, message FROM log WHERE trace = ANY(%s) ORDER BY id", (ids,)).fetchall()
    image = None
    if row["scan_id"]:
        found = db.execute(
            "SELECT i.body FROM scan s JOIN image i ON i.key = s.image_key WHERE s.id = %s", (row["scan_id"],)
        ).fetchone()
        image = bytes(found["body"]) if found else None
    return {
        "scan_id": row["scan_id"],
        "steps": [s | {"minute": clock(s["minute"])} for s in steps],
        "message": json.loads(json.dumps(row["resource"])),
        "image": image,
    }
