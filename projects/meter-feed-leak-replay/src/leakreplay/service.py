"""Puts both readings of the feed side by side and explains each difference from the data itself."""

from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from . import pipeline, rules, sample

BUCKET = 1800
SWEEP = (15, 30, 45, 60, 90, 120)
MAX_ALARMS = 200


@lru_cache(maxsize=1)
def sample_csv() -> str:
    return sample.readings_csv()


@lru_cache(maxsize=1)
def sample_parsed() -> pipeline.Parsed:
    return pipeline.parse(sample_csv())


def _local(ts: int, meter: dict) -> str:
    return datetime.fromtimestamp(ts, ZoneInfo(meter["timezone"])).isoformat()


def _meters(parsed, meters: list) -> list:
    """Configured meters that have readings, plus default settings for any new meter id in the feed."""
    given = {m["id"]: m for m in meters}
    present = list(dict.fromkeys(r.meter_id for r in parsed.rows))
    default = {k: v for k, v in sample.METERS[0].items() if k not in ("id", "name")}
    return [given.get(m) or {**default, "id": m, "name": m} for m in present]


def _overlaps(a_start, a_end, b_start, b_end) -> bool:
    return a_start < b_end and a_end > b_start


def _cause(alarm: dict, parsed, built, real: list, held_by_plan: list, slot: int) -> str:
    meter, low, high = alarm["meter_id"], alarm["start"] - slot, alarm["at"]

    def same(items):
        return [i for i in items if i["meter_id"] == meter]

    if any(_overlaps(alarm["start"], alarm["end"], a["start"], a["end"]) for a in same(real)):
        return "water"
    if any(_overlaps(alarm["start"], alarm["end"], a["start"], a["end"]) for a in same(held_by_plan)):
        return "planned"
    window = [r for r in parsed.rows if r.meter_id == meter and low <= r.ts <= high]
    if len({r.serial for r in window}) > 1:
        return "swap"
    if any(built.fates.get((meter, r.serial, r.ts)) == "dropped: single bad sample" for r in window):
        return "spike"
    kinds = {i.kind for i in built.intervals.get(meter, []) if _overlaps(low, high, i.start, i.end)}
    for kind in ("gap", "reset"):
        if kind in kinds:
            return kind
    return "other"


def _series(intervals: list, first: int, count: int) -> list:
    """Highest litres per minute in each half hour, and whether it was estimated. None where nothing is known."""
    out = [None] * count
    for i in intervals:
        for b in range(max(0, (i.start - first) // BUCKET), min(count, (i.end - 1 - first) // BUCKET + 1)):
            if out[b] is None or i.lpm > out[b][0]:
                out[b] = [round(i.lpm, 1), i.kind == "gap"]
    return out


def evaluate(parsed, meters: list, devices: list, planned: list, minutes: int) -> dict:
    meters = _meters(parsed, meters)
    built = pipeline.rebuild(parsed, devices)
    raw = pipeline.naive(parsed, devices)
    slots = pipeline.cadences(parsed.rows)
    production, alarms, held_by_plan = [], [], []
    for meter in meters:
        found, held = rules.evaluate(built.intervals.get(meter["id"], []), meter, planned, minutes)
        alarms += found
        held_by_plan += held
    for meter in meters:
        production += rules.evaluate(raw.get(meter["id"], []), meter, [], minutes)[0]
    if max(len(production), len(alarms) + len(held_by_plan)) > MAX_ALARMS:
        raise ValueError(f"more than {MAX_ALARMS} alarms; check the site limits and pulse factors, or send less time")
    for alarm in production:
        alarm["cause"] = _cause(alarm, parsed, built, alarms, held_by_plan, slots[alarm["meter_id"]])
    for alarm in alarms:
        alarm["cause"] = "water"

    by_id = {m["id"]: m for m in meters}
    for item in [*production, *alarms, *held_by_plan]:
        meter = by_id[item["meter_id"]]
        for key in ("start", "at", "end"):
            item[f"{key}_local"] = _local(item[key], meter)

    stamps = [r.ts for r in parsed.rows]
    first = min(stamps) // BUCKET * BUCKET if stamps else 0
    count = (max(stamps) - first) // BUCKET + 1 if stamps else 0
    blind = [
        {**h, "since_local": _local(h["since"], by_id[h["meter_id"]])}
        for h in built.held if h["meter_id"] in by_id
    ]
    intervals = [i for found in built.intervals.values() for i in found]
    return {
        "meters": meters,
        "start": first,
        "bucket_seconds": BUCKET,
        "production": sorted(production, key=lambda a: a["at"]),
        "rebuilt": {
            "alarms": sorted(alarms, key=lambda a: a["at"]),
            "held_by_plan": held_by_plan,
            "blind": blind,
            "quality": {
                "rows": len(parsed.rows),
                "rejected": len(parsed.rejects),
                "duplicates": built.duplicates,
                "conflicts": built.conflicts,
                "spikes": built.spikes,
                "out_of_order": built.out_of_order,
                "gaps": sum(i.kind == "gap" for i in intervals),
                "resets": sum(i.kind == "reset" for i in intervals),
                "rollovers": sum(i.kind == "rollover" for i in intervals),
            },
            "rejects": parsed.rejects[:20],
        },
        "series": {
            m["id"]: {
                "production": _series(raw.get(m["id"], []), first, count),
                "rebuilt": _series(built.intervals.get(m["id"], []), first, count),
            }
            for m in meters
        },
    }


def sweep(meters: list, devices: list, planned: list, current: int) -> dict:
    """Run the rule at several durations over the sample week and score it against what the sites found."""
    parsed = sample_parsed()
    built = pipeline.rebuild(parsed, devices)
    leaks = [{**leak, "start": pipeline.epoch(leak["start"]), "end": pipeline.epoch(leak["end"])}
             for leak in sample.LEAKS]
    rows = []
    for minutes in sorted({*SWEEP, current}):
        alarms = []
        for meter in meters:
            alarms += rules.evaluate(built.intervals.get(meter["id"], []), meter, planned, minutes)[0]
        caught, lost, missed, used = 0, 0.0, [], []
        for leak in leaks:
            hits = [a for a in alarms if a["meter_id"] == leak["meter_id"]
                    and _overlaps(a["start"], a["end"], leak["start"], leak["end"])]
            used += hits
            if hits:
                caught += 1
                lost += (min(a["at"] for a in hits) - leak["start"]) / 60 * leak["lpm"]
            else:
                missed.append(leak["what"])
                lost += (leak["end"] - leak["start"]) / 60 * leak["lpm"]
        false = [a["meter_id"] for a in alarms if a not in used]
        rows.append({"minutes": minutes, "caught": caught, "leaks": len(leaks), "missed": missed,
                     "false_closures": len(false), "false_at": false, "litres_lost": round(lost)})
    best = min(rows, key=lambda r: (len(r["missed"]), r["false_closures"], r["litres_lost"]))
    return {
        "rows": rows,
        "recommended": best["minutes"],
        "current": current,
        "blind": sorted({h["meter_id"] for h in built.held}),
    }


def evidence(parsed, devices: list, meter_id: str, start: int, at: int) -> dict:
    """The raw messages around one alarm, in arrival order, with what each reading of the feed did with them."""
    built = pipeline.rebuild(parsed, devices)
    slot = pipeline.cadences(parsed.rows).get(meter_id, 300)
    naive = {i.end: i.litres for i in pipeline.naive(parsed, devices).get(meter_id, [])}
    window = [r for r in parsed.rows if r.meter_id == meter_id and start - 3 * slot <= r.ts <= at + 2 * slot]
    left_out = max(0, len(window) - 40)
    if left_out:
        window = window[:20] + window[-20:]
    seen: set = set()
    read: set = set()  # the current feed takes the first value it gets for an instant
    rows = []
    for r in window:
        key = (r.meter_id, r.serial, r.ts)
        fate = built.fates.get(key, "first reading of this device")
        repeat = (key, r.counter) in seen
        seen.add((key, r.counter))
        if repeat and fate.startswith("counted"):
            fate = "resend, counted once"
        interval = next((i for i in built.intervals.get(meter_id, []) if i.end == r.ts), None)
        rows.append({
            "line": r.line,
            "serial": r.serial,
            "ts": r.ts,
            "counter": r.counter,
            "production_litres": None if r.ts in read else naive.get(r.ts),
            "rebuilt_litres": interval.litres if interval and fate.startswith("counted") else None,
            "fate": fate,
        })
        read.add(r.ts)
    return {"rows": rows, "left_out": left_out}
