"""From profiles to a logging plan: entity paths, one shared timeline, an archetype per column, a Python SDK script,
a dry run against a stub recorder, and the product-feedback roll-up. Rules first; unknown columns are left for the model."""

from __future__ import annotations

import ast
import re
from collections import Counter

from . import profile as P

SEMANTICS = ("angle", "position", "velocity", "acceleration", "angular_velocity", "force", "torque", "current",
             "voltage", "temperature", "pressure", "distance", "count", "exposure", "heading")
RULES = [
    (r"(^|[_.])(j\d|joint|q\d)", "angle"), (r"_deg$|_rad$|theta|yaw|pitch|roll", "angle"),
    (r"accel", "acceleration"), (r"gyro|omega", "angular_velocity"), (r"^v$|vel", "velocity"),
    (r"^(x|y|z)$", "position"), (r"exposure", "exposure"), (r"temp", "temperature"),
    (r"curr|amp", "current"), (r"volt", "voltage"), (r"range|dist", "distance"),
]
STREAM_KIND = [("arm|joint", "arm"), ("imu", "imu"), ("cam|image|frame", "camera"), ("lidar|scan", "lidar"), ("odom|wheel", "odom")]
FEEDBACK = {
    "no_anchor": "Importer needs a way to declare a clock offset for boot-relative streams",
    "unit_mismatch": "Column names lie about units; the importer should sniff magnitude and warn",
    "out_of_order": "Real exports arrive out of order; sort-on-ingest should be a documented default",
    "duplicate_time": "Duplicate timestamps (repeated frames) need an explicit dedupe policy",
    "ragged_array": "Variable-length arrays per row (scans) need a pad-or-drop option",
    "spike": "Sensor outliers: offer a flag-not-drop annotation channel",
    "missing_values": "Blank cells should become gaps in the time series, not zeros",
    "gap": "Dropped samples are normal; show them as gaps and report the missing count",
    "no_time": "Files without a time column need a sequence-number-to-clock mapping",
}
QUESTIONS = {
    "no_anchor": "Does {stream} count from robot boot, and which event or log line gives the wall-clock time of boot?",
    "unit_mismatch": "The {stream} timestamp column name suggests one unit but the values look like another: which is right?",
    "out_of_order": "Why do some {stream} samples arrive out of order: buffering in the driver or the logger?",
    "duplicate_time": "Are the repeated {stream} timestamps one frame logged twice, or two real frames sharing a clock tick?",
    "ragged_array": "Why do some {stream} rows carry shorter arrays: dropped beams, a mode change or a firmware reset?",
    "spike": "Is the extreme {stream} reading a real event (impact, fault) or sensor noise we should flag?",
    "missing_values": "What does a blank {stream} cell mean: sensor offline, not yet calibrated or a logging fault?",
    "gap": "What happened to {stream} during the missing interval: a network drop, a pause or a restart?",
    "no_time": "Where does {stream} keep its time: another file, or a sequence number we should map to the clock?",
}
SAFE = re.compile(r"[^a-z0-9_]+")


def stream_kind(name: str) -> str:
    low = name.lower()
    for pat, kind in STREAM_KIND:
        if re.search(pat, low):
            return kind
    return SAFE.sub("_", low.rsplit(".", 1)[0]).strip("_") or "stream"


def rule_semantic(col: str) -> str | None:
    low = col.lower()
    for pat, sem in RULES:
        if re.search(pat, low):
            return sem
    return None


def safe_path(col: str) -> str:
    return "/".join(SAFE.sub("_", part.lower()).strip("_") or "col" for part in col.split("."))


def build(profiles: list[dict], semantics: dict[str, str], anchors: dict[str, str]) -> dict:
    """semantics: 'stream:col' -> validated model word. anchors: stream name -> stream whose first sample is taken as boot."""
    starts = {p["name"]: p["time"]["start_ns"] for p in profiles if p["time"] and p["time"].get("start_ns")}
    streams = []
    for p in profiles:
        prefix = f"/robot/{stream_kind(p['name'])}"
        t = p["time"]
        blocked, offset, note = None, 0, None
        if not t:
            blocked = "no timestamp column"
        elif t["kind"] == "relative":
            ref = anchors.get(p["name"])
            if ref in starts:
                offset, note = starts[ref], f"ASSUMED: first sample of {ref} is boot; confirm with the customer"
            else:
                blocked = "relative clock with no anchor"
        cols = []
        for c in p["columns"]:
            path = f"{prefix}/{safe_path(c['name'])}"
            if c["kind"] == "number":
                sem, src = rule_semantic(c["name"]), "rule"
                if not sem:
                    sem, src = semantics.get(f"{p['name']}:{c['name']}"), "model"
                cols.append({"column": c["name"], "path": path, "archetype": "Scalars", "semantic": sem, "source": src if sem else "unmapped"})
            elif c["kind"] == "array":
                cols.append({"column": c["name"], "path": path, "archetype": "Points2D", "semantic": "distance", "source": "rule",
                             "note": "angle spacing is not in the file: ask the customer"})
            elif c["kind"] == "text" and c["name"].lower().endswith(("file", "path", "uri")):
                cols.append({"column": c["name"], "path": f"{prefix}/image", "archetype": "EncodedImage", "semantic": None, "source": "rule"})
        kinds = {f["kind"] for f in p["findings"]}
        fixes = [txt for k, txt in (("out_of_order", "sort by timestamp (stable)"), ("duplicate_time", "drop repeated timestamps, keep the first"),
                                    ("ragged_array", "drop short arrays, log the count"), ("missing_values", "skip blank cells (leaves a gap)"),
                                    ("spike", "keep the value, flag it in the report")) if k in kinds]
        streams.append({"name": p["name"], "prefix": prefix, "time_column": t["column"] if t else None, "unit": t["unit"] if t else None,
                        "offset_ns": offset, "blocked": blocked, "note": note, "columns": cols, "fixes": fixes})
    return {"timeline": {"name": "time", "type": "timestamp", "unit": "ns"}, "streams": streams}


def alignment(profiles: list[dict], plan: dict) -> dict:
    spans = {}
    for p, s in zip(profiles, plan["streams"], strict=True):
        t = p["time"]
        if not t or s["blocked"]:
            continue
        if t.get("start_ns") is not None:
            spans[p["name"]] = (t["start_ns"], t["end_ns"])
        elif s["offset_ns"]:
            spans[p["name"]] = (s["offset_ns"], s["offset_ns"] + round(t["span_s"] * 1e9))
    if not spans:
        return {"streams": {}, "overlap_s": None}
    first = min(a for a, _ in spans.values())
    lo, hi = max(a for a, _ in spans.values()), min(b for _, b in spans.values())
    return {"streams": {n: {"starts_after_ms": round((a - first) / 1e6, 1), "span_s": round((b - a) / 1e9, 3)} for n, (a, b) in spans.items()},
            "overlap_s": round(max(0, hi - lo) / 1e9, 3)}


def script(plan: dict) -> str:
    out = ["import rerun as rr", "", 'rr.init("customer_recording", spawn=False)', 'rr.save("customer_recording.rrd")', ""]
    for s in plan["streams"]:
        out.append(f"# {s['name']}")
        if s["blocked"]:
            out += [f"# blocked: {s['blocked']}", ""]
            continue
        out.append(f"for row in load({s['name']!r}):  # sorted by {s['time_column']!r}")
        out.append(f"    rr.set_time(\"time\", timestamp=(row[{s['time_column']!r}] * {_factor(s['unit'])} + {s['offset_ns']}) / 1e9)")
        out += [f"    rr.log({c['path']!r}, rr.{c['archetype']}(row[{c['column']!r}]))" for c in s["columns"]]
        out.append("")
    text = "\n".join(out)
    ast.parse(text)
    return text


def _factor(unit: str | None) -> int:
    return P.UNIT_NS.get(unit or "", 1)


def stream_ns(rows: list[dict], s: dict) -> list[int | None]:
    col = s["time_column"]
    if s["unit"] == "iso8601":
        return [P._iso_ns(r[col]) if isinstance(r.get(col), str) else None for r in rows]
    f = _factor(s["unit"])
    return [round(r[col] * f) if P._isnum(r.get(col)) else None for r in rows]


def dry_run(plan: dict, files: dict[str, list[dict]]) -> list[dict]:
    """Interpret the plan (not the script) against a stub recorder; every entity path must stay monotonic on the timeline."""
    res = []
    for s in plan["streams"]:
        rows = files[s["name"]]
        out = {"stream": s["name"], "rows_in": len(rows), "logged": 0, "dropped_duplicates": 0, "reordered": 0,
               "skipped_blank": 0, "short_arrays_dropped": 0, "status": "blocked: " + s["blocked"] if s["blocked"] else "ok"}
        if not s["blocked"]:
            pairs = [(n, r) for n, r in zip(stream_ns(rows, s), rows, strict=True) if n is not None]
            out["reordered"] = sum(b[0] < a[0] for a, b in zip(pairs, pairs[1:], strict=False))
            pairs.sort(key=lambda x: x[0])
            arrays = Counter(len(r[c["column"]]) for _, r in pairs for c in s["columns"] if c["archetype"] == "Points2D" and isinstance(r.get(c["column"]), list))
            common = arrays.most_common(1)[0][0] if arrays else 0
            seen: set[int] = set()
            last: dict[str, int] = {}
            for n, r in pairs:
                n += s["offset_ns"]
                if n in seen:
                    out["dropped_duplicates"] += 1
                    continue
                seen.add(n)
                for c in s["columns"]:
                    v = r.get(c["column"])
                    if c["archetype"] == "Points2D" and len(v) != common:
                        out["short_arrays_dropped"] += 1
                        continue
                    if c["archetype"] == "Scalars" and not P._isnum(v):
                        out["skipped_blank"] += 1
                        continue
                    if last.get(c["path"], -1) > n:
                        out["status"] = "error: timeline went backwards on " + c["path"]
                    last[c["path"]] = n
                    out["logged"] += 1
        res.append(out)
    return res


def feedback(profiles: list[dict]) -> list[dict]:
    agg: dict[str, list[str]] = {}
    for p in profiles:
        for f in p["findings"]:
            agg.setdefault(f["kind"], []).append(p["name"])
    return [{"kind": k, "streams": sorted(set(v)), "occurrences": len(v), "feedback": FEEDBACK.get(k, "")}
            for k, v in sorted(agg.items(), key=lambda kv: -len(kv[1]))]


def template_questions(profiles: list[dict]) -> list[dict]:
    seen, out = set(), []
    for sev in ("block", "warn", "info"):
        for p in profiles:
            for f in p["findings"]:
                key = (p["name"], f["kind"])
                if f["severity"] == sev and key not in seen and f["kind"] in QUESTIONS:
                    seen.add(key)
                    out.append({"stream": p["name"], "kind": f["kind"], "detail": f["detail"],
                                "question": QUESTIONS[f["kind"]].format(stream=p["name"])})
    return out
