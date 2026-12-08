"""Parse one exported file and measure it. Everything here is deterministic code; the model never sees raw rows."""

from __future__ import annotations

import csv
import io
import json
import math
import re
import statistics
from datetime import datetime

MAX_ROWS = 20_000
UNIT_NS = {"s": 10**9, "ms": 10**6, "us": 10**3, "ns": 1}
NAME_HINT = re.compile(r"(^|_)(t|ts|time|stamp|timestamp|boot_t)(_|$)|_(ns|us|ms)$", re.I)
SUFFIX = re.compile(r"_(ns|us|ms|s)$", re.I)


class ParseError(ValueError):
    pass


def _isnum(v) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def _num(v):
    if isinstance(v, str):
        t = v.strip()
        if t == "":
            return None
        for conv in (int, float):
            try:
                return conv(t)
            except ValueError:
                pass
    return v


def _flatten(obj: dict, prefix: str = "") -> dict:
    out: dict = {}
    for k, v in obj.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "."))
        else:
            out[key] = v
    return out


def parse(name: str, text: str) -> list[dict]:
    low = name.lower()
    try:
        if low.endswith(".csv"):
            rows = [{k: _num(v) for k, v in r.items() if k is not None} for r in csv.DictReader(io.StringIO(text))]
        elif low.endswith(".jsonl"):
            rows = [_flatten(json.loads(line)) for line in text.splitlines() if line.strip()]
            if not all(isinstance(r, dict) for r in rows):
                raise ParseError("each line must be a JSON object")
        elif low.endswith(".json"):
            data = json.loads(text)
            data = data.get("records", data) if isinstance(data, dict) else data
            if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
                raise ParseError("JSON must be a list of objects (or {\"records\": [...]})")
            rows = [_flatten(r) for r in data]
        else:
            raise ParseError("file name must end in .csv, .jsonl or .json")
    except (json.JSONDecodeError, csv.Error) as exc:
        raise ParseError(f"cannot parse {name}: {exc}") from exc
    if not rows:
        raise ParseError(f"{name} has no rows")
    return rows[:MAX_ROWS]


def _iso_ns(s: str) -> int | None:
    try:
        d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        return None
    return round(d.timestamp() * 10**9)


def magnitude_unit(median_abs: float) -> str | None:
    if median_abs >= 1e17:
        return "ns"
    if median_abs >= 1e14:
        return "us"
    if median_abs >= 1e11:
        return "ms"
    if median_abs >= 1e8:
        return "s"
    return None


def name_unit(col: str) -> str | None:
    m = SUFFIX.search(col)
    return m.group(1).lower() if m else None


def detect_time(rows: list[dict]) -> dict | None:
    best = None
    for col in rows[0]:
        vals = [r.get(col) for r in rows]
        score, kind = 0, None
        if NAME_HINT.search(col):
            score += 2
        strs = [v for v in vals if isinstance(v, str)]
        nums = [v for v in vals if _isnum(v)]
        if strs and all(_iso_ns(v) is not None for v in strs[:20]):
            score, kind = score + 3, "iso"
        elif len(nums) >= 0.9 * len(vals):
            med = statistics.median(abs(v) for v in nums)
            if magnitude_unit(med):
                score, kind = score + 3, "epoch"
            elif NAME_HINT.search(col):
                kind = "relative"
            if kind and sum(b >= a for a, b in zip(nums, nums[1:], strict=False)) >= 0.9 * (len(nums) - 1):
                score += 1
        if kind and (best is None or score > best["score"]):
            best = {"col": col, "kind": kind, "score": score}
    return best if best and best["score"] >= 3 else None


def to_ns(rows: list[dict], t: dict) -> tuple[list[int | None], str, str | None]:
    """Return timestamps in ns (None where unreadable), the unit decided, and a unit-mismatch note."""
    col = t["col"]
    if t["kind"] == "iso":
        return [(_iso_ns(r[col]) if isinstance(r.get(col), str) else None) for r in rows], "iso8601", None
    nums = [r[col] for r in rows if _isnum(r.get(col))]
    hinted = name_unit(col)
    if t["kind"] == "epoch":
        unit = magnitude_unit(statistics.median(abs(v) for v in nums)) or "s"
        note = f"column name says {hinted} but the values are {unit}" if hinted and hinted != unit else None
    else:
        unit, note = hinted or "s", None
    f = UNIT_NS[unit]
    return [(round(r[col] * f) if _isnum(r.get(col)) else None) for r in rows], unit, note


def _gaps(ts: list[int], median_dt: int) -> list[dict]:
    out = []
    for a, b in zip(ts, ts[1:], strict=False):
        if b - a > 3.5 * median_dt:
            out.append({"at_ms": round((a - ts[0]) / 1e6, 1), "missing_samples": round((b - a) / median_dt) - 1})
    return out


def _spikes(vals: list[float]) -> list[dict]:
    if len(vals) < 50:
        return []
    med = statistics.median(vals)
    mad = statistics.median(abs(v - med) for v in vals)
    if mad == 0:
        return []
    return [{"row": i, "value": v} for i, v in enumerate(vals) if abs(v - med) > 8 * 1.4826 * mad][:3]


def profile(name: str, text: str) -> dict:
    rows = parse(name, text)
    t = detect_time(rows)
    findings: list[dict] = []
    out: dict = {"name": name, "rows": len(rows), "columns": [], "time": None, "findings": findings}
    ts_col = t["col"] if t else None
    if t:
        ns, unit, note = to_ns(rows, t)
        valid = [(i, v) for i, v in enumerate(ns) if v is not None]
        stamps = [v for _, v in valid]
        out["time"] = {"column": ts_col, "kind": t["kind"], "unit": unit}
        if note:
            findings.append({"kind": "unit_mismatch", "severity": "warn", "detail": f"{ts_col}: {note}"})
        order = sum(b < a for a, b in zip(stamps, stamps[1:], strict=False))
        if order:
            findings.append({"kind": "out_of_order", "severity": "warn", "detail": f"{order} samples arrive before an earlier one"})
        srt = sorted(stamps)
        dups = sum(b == a for a, b in zip(srt, srt[1:], strict=False))
        if dups:
            findings.append({"kind": "duplicate_time", "severity": "warn", "detail": f"{dups} samples repeat the previous timestamp"})
        deltas = [b - a for a, b in zip(srt, srt[1:], strict=False) if b > a]
        if deltas:
            med = int(statistics.median(deltas))
            out["time"]["rate_hz"] = round(1e9 / med, 2)
            out["time"]["start_ns"] = srt[0] if t["kind"] != "relative" else None
            out["time"]["end_ns"] = srt[-1] if t["kind"] != "relative" else None
            out["time"]["span_s"] = round((srt[-1] - srt[0]) / 1e9, 3)
            gaps = _gaps(srt, med)
            for g in gaps:
                findings.append({"kind": "gap", "severity": "info",
                                 "detail": f"{g['missing_samples']} samples missing at +{g['at_ms']} ms"})
        if t["kind"] == "relative":
            findings.append({"kind": "no_anchor", "severity": "block",
                             "detail": f"{ts_col} counts from an unknown start ({unit} since boot); no wall-clock reference in the file"})
    else:
        findings.append({"kind": "no_time", "severity": "block", "detail": "no timestamp column found"})
    for col in rows[0]:
        if col == ts_col:
            continue
        vals = [r.get(col) for r in rows]
        lists = [v for v in vals if isinstance(v, list)]
        nums = [v for v in vals if _isnum(v)]
        entry: dict = {"name": col}
        if lists:
            lens = {}
            for v in lists:
                lens[len(v)] = lens.get(len(v), 0) + 1
            entry.update(kind="array", lengths=lens)
            if len(lens) > 1:
                common = max(lens, key=lens.get)
                bad = sum(c for n, c in lens.items() if n != common)
                findings.append({"kind": "ragged_array", "severity": "warn",
                                 "detail": f"{col}: {bad} of {len(lists)} arrays are not {common} long ({sorted(lens)})"})
        elif len(nums) >= 0.5 * len(vals):
            blank = sum(not _isnum(v) for v in vals)
            entry.update(kind="number", min=min(nums), max=max(nums), blank=blank)
            if blank:
                findings.append({"kind": "missing_values", "severity": "info", "detail": f"{col}: {blank} blank or NaN values"})
            sp = _spikes(nums)
            if sp:
                findings.append({"kind": "spike", "severity": "warn",
                                 "detail": f"{col}: {len(sp)} value(s) far outside the normal range (e.g. {sp[0]['value']})"})
        else:
            entry["kind"] = "text"
        out["columns"].append(entry)
    return out
