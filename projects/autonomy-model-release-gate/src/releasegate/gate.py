"""The release rules. A slice passes only when the data rules out a drop larger than the allowed one."""

import csv
import io
import math

from . import data

Z = 1.96
MAX_ROWS = 200
MAX_EVENTS = 10_000_000


def wilson(found: int, n: int) -> tuple[float, float]:
    p, z2 = found / n, Z * Z
    mid = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(0.0, mid - half), min(1.0, mid + half)


def difference(shipped: int, candidate: int, n: int) -> tuple[float, float, float]:
    """Candidate recall minus shipped recall with Newcombe's 95 percent interval."""
    p1, p2 = shipped / n, candidate / n
    l1, u1 = wilson(shipped, n)
    l2, u2 = wilson(candidate, n)
    d = p2 - p1
    return d, d - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2), d + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2)


def events_to_pass(row: dict, max_drop: float) -> int | None:
    """Smallest sample, to within 2 percent, that passes if the observed rates stay the same."""
    n = row["events"]
    p1, p2 = row["shipped_found"] / n, row["candidate_found"] / n
    while n <= MAX_EVENTS:
        n = math.ceil(n * 1.02)
        if difference(round(n * p1), round(n * p2), n)[1] >= -max_drop:
            return n
    return None


def judge(row: dict, max_drop: float, min_events: int) -> dict:
    n = row["events"]
    d, lo, hi = difference(row["shipped_found"], row["candidate_found"], n)
    need = None
    if n < min_events:
        verdict, need = "few", min_events
    elif lo >= -max_drop:
        verdict = "pass"
    elif d < -max_drop and hi < 0:
        verdict = "worse"
    else:
        verdict = "unproven"
        if d > -max_drop:
            need = events_to_pass(row, max_drop)
    return row | {
        "shipped_recall": row["shipped_found"] / n,
        "candidate_recall": row["candidate_found"] / n,
        "change": d,
        "low": lo,
        "high": hi,
        "verdict": verdict,
        "events_needed": need,
    }


def false_alarms(shipped: int, candidate: int, limit: float) -> dict:
    """Phantom detections over the same distance. A rise counts only when it is over the limit and clear of chance."""
    ratio = candidate / shipped if shipped else math.inf if candidate else 1.0
    total = shipped + candidate
    low_share = wilson(candidate, total)[0] if total else 0.0
    return {"shipped": shipped, "candidate": candidate, "rise": ratio - 1, "over": ratio > 1 + limit and low_share > 0.5}


def named(rows: list[dict]) -> str:
    return "; ".join(f"{r['condition']} {data.OBJECTS[r['object']]}" for r in rows) + "."


def run(candidate: str, computer: str, precision: str, max_drop: float, min_events: int, budget_ms: float, phantom_limit: float) -> dict:
    rows = [judge(r, max_drop, min_events) for r in data.slices(candidate, precision)]
    model = data.CANDIDATES[candidate]
    latency = round(model["latency_ms"] * data.COMPUTERS[computer]["factor"] * data.PRECISIONS[precision]["speed"], 1)
    sites = []
    for key, name in data.SITES.items():
        mine = [r for r in rows if r["site"] == key]
        worse = [r for r in mine if r["verdict"] == "worse"]
        open_critical = [r for r in mine if r["critical"] and r["verdict"] in ("unproven", "few")]
        watch = [r for r in mine if not r["critical"] and r["verdict"] in ("unproven", "few")]
        alarms = false_alarms(data.SHIPPED_PHANTOM[key], model["phantom"][key], phantom_limit)
        reasons = []
        if latency > budget_ms:
            reasons.append(f"Too slow: {latency:g} ms for a budget of {budget_ms:g} ms.")
        if worse:
            reasons.append(f"Worse on {len(worse)} slice(s): " + named(worse))
        if open_critical:
            reasons.append(f"Not proven for people on {len(open_critical)} slice(s): " + named(open_critical))
        if alarms["over"]:
            reasons.append(f"False detections up {alarms['rise']:.0%} ({alarms['shipped']} to {alarms['candidate']}).")
        sites.append(
            {
                "key": key,
                "name": name,
                "decision": "hold" if reasons else "ship",
                "reasons": reasons or ["No slice for people is open and nothing is measurably worse."],
                "watch": [r["slice"] for r in watch],
                "false_alarms": alarms,
                "kilometers": data.KILOMETERS[key],
            }
        )
    result = {"latency_ms": latency, "budget_ms": budget_ms, "sites": sites, "slices": rows}
    result["brief"] = brief(model["name"], data.COMPUTERS[computer]["name"], data.PRECISIONS[precision]["name"], max_drop, result)
    return result


def brief(model: str, computer: str, precision: str, max_drop: float, result: dict) -> str:
    lines = [
        f"Release check: {model}",
        f"Target: {computer}, {precision}. Latency {result['latency_ms']:g} ms, budget {result['budget_ms']:g} ms.",
        f"Rule: at 95 percent confidence, recall may not drop more than {max_drop * 100:g} point(s) on a slice.",
        "",
    ]
    for s in result["sites"]:
        lines.append(f"{s['name']}: {s['decision'].upper()}. " + " ".join(s["reasons"]))
        if s["watch"]:
            lines.append(f"  Watch after release: {len(s['watch'])} vehicle slice(s) not yet proven.")
    need = [r for r in result["slices"] if r["verdict"] in ("unproven", "few") and r["events_needed"]]
    if need:
        lines += ["", "Collect before the next check:"]
        lines += [f"  {r['slice']}: about {r['events_needed'] - r['events']:,} more labeled events" for r in need]
    lines += ["", "All data in this brief is made up."]
    return "\n".join(lines)


def check_csv(text: str, max_drop: float, min_events: int) -> list[dict]:
    """A visitor's own results. Raises ValueError with the line and the field."""
    reader = csv.DictReader(io.StringIO(text.strip()), skipinitialspace=True)
    wanted = ("slice", "events", "shipped_found", "candidate_found")
    missing = [f for f in wanted if f not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"Line 1: the header is missing {', '.join(missing)}.")
    rows = []
    for line, raw in enumerate(reader, start=2):
        if len(rows) >= MAX_ROWS:
            raise ValueError(f"Line {line}: at most {MAX_ROWS} slices.")
        name = (raw["slice"] or "").strip()
        if not name:
            raise ValueError(f"Line {line}: slice is empty.")
        row = {"slice": name[:120]}
        for field in wanted[1:]:
            value = (raw[field] or "").strip()
            if not (value.isascii() and value.isdigit()) or len(value) > 9:
                raise ValueError(f"Line {line}: {field} must be a whole number.")
            row[field] = int(value)
        if not 1 <= row["events"] <= MAX_EVENTS:
            raise ValueError(f"Line {line}: events must be between 1 and {MAX_EVENTS:,}.")
        for field in wanted[2:]:
            if row[field] > row["events"]:
                raise ValueError(f"Line {line}: {field} cannot be more than events.")
        rows.append(judge(row, max_drop, min_events))
    if not rows:
        raise ValueError("Line 2: add at least one slice.")
    return rows
