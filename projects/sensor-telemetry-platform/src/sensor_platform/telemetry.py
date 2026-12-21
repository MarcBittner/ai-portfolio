"""Event-driven sensor telemetry: schema validation, idempotent batch ingest with retries and a
dead-letter path, derived hourly/daily rollups, tiered retention and SLOs. In-memory only."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

METRICS: dict[str, dict[str, Any]] = {
    "co2_ppm": {"label": "CO₂", "unit": "ppm", "min": 300.0, "max": 20000.0},
    "ch4_ppb": {"label": "CH₄", "unit": "ppb", "min": 1000.0, "max": 50000.0},
    "n2o_ppb": {"label": "N₂O", "unit": "ppb", "min": 200.0, "max": 20000.0},
    "air_temp_c": {"label": "Air temperature", "unit": "°C", "min": -40.0, "max": 60.0},
    "soil_moisture_pct": {"label": "Soil moisture", "unit": "%", "min": 0.0, "max": 100.0},
    "par_umol": {"label": "PAR", "unit": "µmol/m²/s", "min": 0.0, "max": 3000.0},
}
SITES = [
    "Tallgrass Plot 1", "Tallgrass Plot 2", "Riparian Buffer North", "Riparian Buffer South",
    "Maize Block A", "Maize Block B", "Wetland Transect 1", "Wetland Transect 2",
    "Alpine Meadow East", "Alpine Meadow West", "Peat Core Site 3", "Peat Core Site 4",
    "Coastal Marsh 1", "Coastal Marsh 2", "Orchard Row 5", "Orchard Row 6",
    "Prairie Restore 7", "Prairie Restore 8", "Forest Edge 9", "Forest Edge 10",
    "Tundra Station 11", "Tundra Station 12", "Littoral Buoy 13", "Littoral Buoy 14",
]
LATE_AFTER_S = 300
MAX_LATENESS_S = 7 * 24 * 3600
FUTURE_SKEW_S = 300
MAX_ATTEMPTS = 3
DEFAULT_POLICY = {"raw_days": 30, "hourly_days": 400, "daily_days": 2555}
BUCKETS = ("raw", "1h", "1d")
SLO_TARGETS = {"success": 0.99, "dlq": 0.01, "lag_p95_s": 120.0}


class TransientDeliveryError(Exception):
    """A simulated transient handler failure: the message is retried."""


def site_for(device_id: str) -> str:
    digits = "".join(ch for ch in device_id if ch.isdigit())
    if device_id.startswith("STN-") and digits:
        return SITES[(int(digits) - 1) % len(SITES)]
    return "Unassigned site"


def _agg_add(store: dict[tuple[str, str], dict[int, list[float]]], key: tuple[str, str],
             bucket_ts: int, value: float) -> None:
    buckets = store.setdefault(key, {})
    b = buckets.get(bucket_ts)
    if b is None:
        buckets[bucket_ts] = [1.0, value, value, value]
    else:
        b[0] += 1.0
        if value < b[1]:
            b[1] = value
        if value > b[2]:
            b[2] = value
        b[3] += value


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = max(0, math.ceil(0.95 * len(s)) - 1)
    return s[idx]


def validate_policy(raw_days: int, hourly_days: int, daily_days: int) -> dict[str, int]:
    vals = {"raw_days": int(raw_days), "hourly_days": int(hourly_days), "daily_days": int(daily_days)}
    if not (1 <= vals["raw_days"] <= vals["hourly_days"] <= vals["daily_days"] <= 3650):
        raise ValueError("retention must satisfy 1 <= raw_days <= hourly_days <= daily_days <= 3650")
    return vals


def _parse_ts(raw: Any) -> float | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        v = float(raw)
        return v if math.isfinite(v) else None
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
    return None


def _validate(event: dict[str, Any], received_at: float) -> tuple[dict[str, Any] | None, str | None, str | None]:
    if not isinstance(event, dict):
        return None, "schema_invalid", "event is not an object"
    device_id = event.get("device_id")
    if not isinstance(device_id, str) or not (1 <= len(device_id) <= 32) or not all(
        ch.isalnum() or ch in "-_" for ch in device_id
    ):
        return None, "schema_invalid", "device_id must be 1-32 letters, digits, dash or underscore"
    seq = event.get("seq")
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
        return None, "schema_invalid", "seq must be a non-negative integer"
    ts = _parse_ts(event.get("ts"))
    if ts is None:
        return None, "schema_invalid", "ts must be epoch seconds or an ISO-8601 timestamp"
    if ts > received_at + FUTURE_SKEW_S:
        return None, "timestamp_in_future", f"reading ts is {int(ts - received_at)}s ahead of receipt"
    if received_at - ts > MAX_LATENESS_S:
        return None, "too_late", f"reading arrived {int((received_at - ts) / 86400)} days late (limit 7 days)"
    readings = event.get("readings")
    if not isinstance(readings, list) or not (1 <= len(readings) <= 64):
        return None, "schema_invalid", "readings must be a list of 1 to 64 items"
    parsed: list[tuple[str, float]] = []
    for item in readings:
        if not isinstance(item, dict):
            return None, "schema_invalid", "each reading must be an object"
        metric = item.get("metric")
        if metric not in METRICS:
            return None, "schema_invalid", f"unknown metric {metric!r}"
        value = item.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            return None, "schema_invalid", f"value for {metric} must be a finite number"
        spec = METRICS[metric]
        if not (spec["min"] <= float(value) <= spec["max"]):
            return None, "value_out_of_range", (
                f"{metric}={value} outside {spec['min']:g}..{spec['max']:g} {spec['unit']}"
            )
        parsed.append((metric, float(value)))
    fw = event.get("fw")
    if not isinstance(fw, str) or not fw:
        fw = "unknown"
    return {"device_id": device_id, "seq": seq, "ts": ts, "fw": fw[:16], "readings": parsed}, None, None


@dataclass
class TelemetryStore:
    raw: dict[tuple[str, str], list[tuple[float, float]]] = field(default_factory=dict)
    hourly: dict[tuple[str, str], dict[int, list[float]]] = field(default_factory=dict)
    daily: dict[tuple[str, str], dict[int, list[float]]] = field(default_factory=dict)
    seen: set[tuple[str, int]] = field(default_factory=set)
    devices: dict[str, dict[str, Any]] = field(default_factory=dict)
    policy: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_POLICY))
    stats: dict[str, Any] = field(default_factory=lambda: {
        "events_received": 0, "accepted_events": 0, "duplicate_events": 0, "quarantined_events": 0,
        "readings_stored": 0, "late_events": 0, "retries": 0, "dlq_by_reason": {},
    })
    lags: list[float] = field(default_factory=list)
    dlq_tail: list[dict[str, Any]] = field(default_factory=list)
    last_receipt: dict[str, Any] | None = None

    def _handle(self, event: dict[str, Any], now: float, fail: bool) -> tuple[str, str, dict[str, Any]]:
        if fail:
            raise TransientDeliveryError("simulated transient delivery failure")
        received_at = event.get("received_at") if isinstance(event, dict) else None
        if isinstance(received_at, bool) or not isinstance(received_at, (int, float)) or not math.isfinite(float(received_at)):
            received_at = now
        received_at = min(float(received_at), now)
        norm, code, detail = _validate(event, received_at)
        if code:
            return "quarantined", code, {"detail": detail or code}
        assert norm is not None
        key = (norm["device_id"], norm["seq"])
        if key in self.seen:
            return "duplicate", "duplicate_seq", {"detail": "same device_id and seq already stored"}
        self.seen.add(key)
        device_id = norm["device_id"]
        dev = self.devices.get(device_id)
        if dev is None:
            dev = self.devices[device_id] = {
                "first_seen": norm["ts"], "last_seen": norm["ts"], "fw": norm["fw"],
                "events": 0, "readings": 0,
            }
        dev["events"] += 1
        dev["readings"] += len(norm["readings"])
        dev["last_seen"] = max(dev["last_seen"], norm["ts"])
        dev["first_seen"] = min(dev["first_seen"], norm["ts"])
        for metric, value in norm["readings"]:
            self._add_reading(device_id, metric, norm["ts"], value)
        lag = received_at - norm["ts"]
        return "accepted", "accepted", {"readings": len(norm["readings"]), "lag": lag}

    def _add_reading(self, device_id: str, metric: str, ts: float, value: float) -> None:
        self.raw.setdefault((device_id, metric), []).append((ts, value))
        _agg_add(self.hourly, (device_id, metric), int(ts // 3600 * 3600), value)
        _agg_add(self.daily, (device_id, metric), int(ts // 86400 * 86400), value)

    def ingest(self, events: list[Any], now: float | None = None,
               fail_attempts: dict[int, int] | None = None) -> dict[str, Any]:
        now = float(now if now is not None else time.time())
        fail_attempts = fail_attempts or {}
        receipt: dict[str, Any] = {
            "total_events": 0, "accepted_events": 0, "duplicate_events": 0,
            "quarantined_events": 0, "readings_stored": 0, "late_events": 0, "retries": 0,
            "dlq": [], "dlq_by_reason": {},
        }
        batch_lags: list[float] = []
        for i, event in enumerate(events):
            receipt["total_events"] += 1
            self.stats["events_received"] += 1
            attempts = 0
            while True:
                try:
                    status, code, info = self._handle(event, now, fail_attempts.get(i, 0) > attempts)
                    break
                except TransientDeliveryError:
                    attempts += 1
                    receipt["retries"] += 1
                    self.stats["retries"] += 1
                    if attempts >= MAX_ATTEMPTS:
                        status, code, info = "quarantined", "handler_retries_exhausted", {
                            "detail": f"delivery failed {MAX_ATTEMPTS} times"
                        }
                        break
            if status == "accepted":
                receipt["accepted_events"] += 1
                receipt["readings_stored"] += info["readings"]
                self.stats["accepted_events"] += 1
                self.stats["readings_stored"] += info["readings"]
                lag = float(info["lag"])
                batch_lags.append(lag)
                self.lags.append(lag)
                if lag > LATE_AFTER_S:
                    receipt["late_events"] += 1
                    self.stats["late_events"] += 1
            elif status == "duplicate":
                receipt["duplicate_events"] += 1
                self.stats["duplicate_events"] += 1
            else:
                receipt["quarantined_events"] += 1
                self.stats["quarantined_events"] += 1
                self.stats["dlq_by_reason"][code] = self.stats["dlq_by_reason"].get(code, 0) + 1
                receipt["dlq_by_reason"][code] = receipt["dlq_by_reason"].get(code, 0) + 1
                entry = {"index": i, "device_id": event.get("device_id") if isinstance(event, dict) else None,
                         "reason": code, "detail": info["detail"]}
                if len(receipt["dlq"]) < 25:
                    receipt["dlq"].append(entry)
                self.dlq_tail.append(entry)
                self.dlq_tail = self.dlq_tail[-25:]
        if len(self.lags) > 50000:
            self.lags = self.lags[-20000:]
        receipt["batch_lag_p95_s"] = round(_p95(batch_lags), 2)
        self.last_receipt = receipt
        return receipt

    def tier_counts(self) -> dict[str, int]:
        return {
            "raw": sum(len(v) for v in self.raw.values()),
            "hourly": sum(len(b) for b in self.hourly.values()),
            "daily": sum(len(b) for b in self.daily.values()),
        }

    def query(self, device_id: str, metric: str, bucket: str = "raw",
              start: float | None = None, end: float | None = None) -> dict[str, Any]:
        if metric not in METRICS:
            raise KeyError("unknown metric")
        if bucket not in BUCKETS:
            raise KeyError("bucket must be raw, 1h or 1d")
        rows: list[dict[str, float]] = []
        if bucket == "raw":
            for ts, value in sorted(self.raw.get((device_id, metric), [])):
                if start is not None and ts < start:
                    continue
                if end is not None and ts > end:
                    continue
                rows.append({"t": round(ts, 1), "count": 1, "min": round(value, 3),
                             "max": round(value, 3), "avg": round(value, 3)})
        else:
            src = self.hourly if bucket == "1h" else self.daily
            for ts in sorted(src.get((device_id, metric), {})):
                if start is not None and ts < start:
                    continue
                if end is not None and ts > end:
                    continue
                count, lo, hi, total = src[(device_id, metric)][ts]
                rows.append({"t": ts, "count": int(count), "min": round(lo, 3),
                             "max": round(hi, 3), "avg": round(total / count, 3)})
        if rows:
            total_count = sum(r["count"] for r in rows)
            total_sum = sum(r["avg"] * r["count"] for r in rows)
            summary = {
                "points": int(total_count), "buckets": len(rows),
                "min": min(r["min"] for r in rows), "max": max(r["max"] for r in rows),
                "avg": round(total_sum / total_count, 3),
                "first_ts": rows[0]["t"], "last_ts": rows[-1]["t"],
            }
        else:
            summary = {"points": 0, "buckets": 0, "min": None, "max": None, "avg": None,
                       "first_ts": None, "last_ts": None}
        return {"device_id": device_id, "metric": metric, "bucket": bucket, "unit": METRICS[metric]["unit"],
                "series": rows, "summary": summary}

    def preview_retention(self, raw_days: int, hourly_days: int, daily_days: int,
                          now: float | None = None) -> dict[str, Any]:
        policy = validate_policy(raw_days, hourly_days, daily_days)
        now = float(now if now is not None else time.time())
        cut_raw = now - policy["raw_days"] * 86400
        cut_hour = now - policy["hourly_days"] * 86400
        cut_day = now - policy["daily_days"] * 86400
        exp_raw = sum(1 for pts in self.raw.values() for ts, _ in pts if ts < cut_raw)
        exp_hour = sum(1 for b in self.hourly.values() for ts in b if ts < cut_hour)
        exp_day = sum(1 for b in self.daily.values() for ts in b if ts < cut_day)
        tiers = self.tier_counts()
        return {
            "policy": policy,
            "expiring": {"raw": exp_raw, "hourly": exp_hour, "daily": exp_day},
            "remaining": {"raw": tiers["raw"] - exp_raw, "hourly": tiers["hourly"] - exp_hour,
                          "daily": tiers["daily"] - exp_day},
            "current": {"raw": tiers["raw"], "hourly": tiers["hourly"], "daily": tiers["daily"]},
        }

    def apply_retention(self, raw_days: int, hourly_days: int, daily_days: int,
                        now: float | None = None) -> dict[str, Any]:
        policy = validate_policy(raw_days, hourly_days, daily_days)
        preview = self.preview_retention(raw_days, hourly_days, daily_days, now)
        now = float(now if now is not None else time.time())
        cut_raw = now - policy["raw_days"] * 86400
        cut_hour = now - policy["hourly_days"] * 86400
        cut_day = now - policy["daily_days"] * 86400
        for key in list(self.raw):
            kept = [(ts, v) for ts, v in self.raw[key] if ts >= cut_raw]
            if kept:
                self.raw[key] = kept
            else:
                del self.raw[key]
        for tier, cut in ((self.hourly, cut_hour), (self.daily, cut_day)):
            for key in list(tier):
                kept_b = {ts: b for ts, b in tier[key].items() if ts >= cut}
                if kept_b:
                    tier[key] = kept_b
                else:
                    del tier[key]
        self.policy = policy
        return {"policy": policy, "dropped": preview["expiring"], "remaining": self.tier_counts()}

    def slo(self) -> dict[str, Any]:
        st = self.stats
        valid = st["accepted_events"] + st["quarantined_events"]
        success = st["accepted_events"] / valid if valid else 1.0
        dlq_rate = st["quarantined_events"] / st["events_received"] if st["events_received"] else 0.0
        p95 = _p95(self.lags)
        bad_budget = max(1.0, valid * (1 - SLO_TARGETS["success"]))
        budget_used = (valid - st["accepted_events"]) / bad_budget * 100.0 if valid else 0.0
        return {
            "slis": [
                {"key": "ingest_success", "label": "Ingest success rate", "value": round(success * 100, 2),
                 "display": f"{round(success * 100, 2)}%", "target": "≥ 99.0%", "ok": success >= SLO_TARGETS["success"],
                 "detail": f"{st['accepted_events']} of {valid} valid events accepted"},
                {"key": "dlq_rate", "label": "Dead-letter rate", "value": round(dlq_rate * 100, 3),
                 "display": f"{round(dlq_rate * 100, 3)}%", "target": "≤ 1.0%", "ok": dlq_rate <= SLO_TARGETS["dlq"],
                 "detail": f"{st['quarantined_events']} of {st['events_received']} events quarantined"},
                {"key": "freshness_p95", "label": "Ingest lag p95", "value": round(p95, 1),
                 "display": f"{round(p95, 1)} s", "target": "≤ 120 s", "ok": p95 <= SLO_TARGETS["lag_p95_s"],
                 "detail": f"{st['late_events']} events arrived more than 300 s late"},
                {"key": "error_budget", "label": "Error budget used", "value": round(budget_used, 1),
                 "display": f"{round(budget_used, 1)}%", "target": "≤ 100%", "ok": budget_used <= 100.0,
                 "detail": f"{st['quarantined_events']} bad events against a {round(bad_budget, 1)} event budget"},
            ],
            "stats": {
                "events_received": st["events_received"], "accepted_events": st["accepted_events"],
                "duplicate_events": st["duplicate_events"],
                "quarantined_events": st["quarantined_events"],
                "readings_stored": st["readings_stored"], "late_events": st["late_events"],
                "retries": st["retries"], "dlq_by_reason": dict(st["dlq_by_reason"]),
            },
            "tiers": self.tier_counts(),
        }

    def fleet(self) -> dict[str, Any]:
        devices = [
            {"device_id": dev_id, "site": site_for(dev_id), **info}
            for dev_id, info in sorted(self.devices.items())
        ]
        return {"devices": devices, "count": len(devices)}


def simulate_traffic(seed: int = 7, now: float | None = None, days: int = 10,
                     device_count: int = 24) -> list[dict[str, Any]]:
    """A deterministic day-and-a-bit of simulated field-station gateway traffic, with replays (duplicates),
    a connectivity backlog (late), and a few malformed, out-of-range and stale payloads."""
    now = float(now if now is not None else time.time())
    rng = random.Random(seed)
    start = now - days * 86400
    events: list[dict[str, Any]] = []
    for d in range(device_count):
        dev_id = f"STN-{d + 1:03d}"
        base = {
            "co2_ppm": rng.uniform(410, 470),
            "ch4_ppb": rng.uniform(1850, 2100),
            "n2o_ppb": rng.uniform(325, 345),
            "air_temp_c": rng.uniform(8, 22),
            "soil_moisture_pct": rng.uniform(22, 48),
            "par_umol": rng.uniform(400, 900),
        }
        for h in range(days * 24):
            ts = start + h * 3600 + (d % 6) * 37
            hour = (ts % 86400) / 3600.0
            daylight = max(0.0, math.sin(math.pi * (hour - 6) / 12)) if 6 <= hour <= 18 else 0.0
            values = {
                "co2_ppm": base["co2_ppm"] + 45 * math.sin(2 * math.pi * (hour - 4) / 24) + rng.gauss(0, 4),
                "ch4_ppb": base["ch4_ppb"] + 35 * math.sin(2 * math.pi * (hour - 3) / 24) + rng.gauss(0, 8),
                "n2o_ppb": base["n2o_ppb"] + 6 * math.sin(2 * math.pi * hour / 24) + rng.gauss(0, 1.5),
                "air_temp_c": base["air_temp_c"] + 7 * math.sin(2 * math.pi * (hour - 9) / 24) + rng.gauss(0, 0.6),
                "soil_moisture_pct": max(5.0, base["soil_moisture_pct"] - 0.02 * h + rng.gauss(0, 0.4)),
                "par_umol": base["par_umol"] * daylight + (rng.gauss(0, 8) if daylight > 0 else 0.0),
            }
            received = ts + rng.uniform(2, 12)
            events.append({
                "device_id": dev_id, "seq": h, "ts": round(ts, 1), "fw": "2.4.1",
                "received_at": round(received, 1),
                "readings": [{"metric": m, "value": round(v, 2)} for m, v in values.items()],
            })
    # 12 gateway replays (at-least-once delivery): same device_id and seq, delivered again later.
    for i in range(12):
        src = events[(i * 419) % len(events)]
        replay = {**src, "received_at": round(src["received_at"] + 120.0, 1)}
        events.append(replay)
    # 4 backlog messages from a brief cellular outage: new sequence numbers, accepted but flagged late.
    for i in range(4):
        src = events[(i * 977 + 130) % (len(events) - 12)]
        events.append({**src, "seq": days * 24 + i, "received_at": round(src["ts"] + 4200.0, 1)})
    # 2 schema-invalid payloads.
    events.append({"device_id": "", "seq": 900001, "ts": round(now - 600, 1), "readings": []})
    events.append({"device_id": "STN-001", "seq": 900002, "ts": round(now - 500, 1),
                   "readings": "not-a-list"})
    # 1 out-of-range value and 1 stale payload (over 7 days late).
    events.append({"device_id": "STN-003", "seq": 900003, "ts": round(now - 400, 1),
                   "received_at": round(now - 390, 1),
                   "readings": [{"metric": "co2_ppm", "value": 999999}]})
    events.append({"device_id": "STN-004", "seq": 900004, "ts": round(now - 9 * 86400, 1),
                   "received_at": round(now - 3600, 1),
                   "readings": [{"metric": "air_temp_c", "value": 12.0}]})
    # 1 timestamp in the future relative to receipt.
    events.append({"device_id": "STN-005", "seq": 900005, "ts": round(now + 3600, 1),
                   "received_at": round(now - 300, 1),
                   "readings": [{"metric": "air_temp_c", "value": 14.0}]})
    return events
