"""Structured ingest: map each lab's columns and units onto one schema, and hold back rows that fail a check."""
import csv
import io
import re

FIELDS = {
    "hole_id": ("holeid", "hole", "bhid", "drillhole"),
    "sample_id": ("sampleid", "sample", "sampleno"),
    "from": ("from", "depthfrom"),
    "to": ("to", "depthto"),
    "cu": ("cu", "copper"),
    "co": ("co", "cobalt"),
    "ni": ("ni", "nickel"),
}
UNITS = {"pct": ("%", 1.0), "percent": ("%", 1.0), "%": ("%", 1.0), "ppm": ("ppm", 1e-4), "ppb": ("ppb", 1e-7),
         "m": ("m", 1.0), "ft": ("ft", 0.3048)}
ELEMENTS = ("cu", "co", "ni")


def map_column(header: str) -> dict:
    words = [w for w in re.split(r"[^a-z%]+", header.lower()) if w]
    unit = words.pop() if len(words) > 1 and words[-1] in UNITS else ""
    name = "".join(words)
    field = next((f for f, names in FIELDS.items() if name in names), "")
    if field in ELEMENTS and UNITS.get(unit, ("",))[0] not in ("%", "ppm", "ppb"):
        field = ""
    if field in ("from", "to") and unit not in ("m", "ft"):
        field = ""
    target = {"from": "from_m", "to": "to_m", "cu": "cu_pct", "co": "co_pct", "ni": "ni_pct"}.get(field, field)
    factor = UNITS[unit][1] if unit else 1.0
    change = "" if factor == 1.0 else f"{UNITS[unit][0]} to {'m' if field in ('from', 'to') else '%'} (x {factor:g})"
    return {"source": header, "field": field, "target": target, "factor": factor, "change": change}


def read(text: str) -> tuple[list[dict], list[dict]]:
    reader = csv.DictReader(io.StringIO(text))
    mapping = [map_column(h) for h in reader.fieldnames or []]
    return mapping, list(reader)


def hole_key(value: str) -> str:
    return re.sub(r"[\s\-_]", "", value).upper()


def check(raw: dict, mapping: list[dict], holes: set[str], samples: set[str],
          intervals: dict[str, list[tuple[float, float]]]) -> tuple[dict, str]:
    """Return (record, "") when the row can be loaded, or ({}, reason) when it must be held."""
    by_field = {m["field"]: m for m in mapping if m["field"]}
    missing = [f for f in ("hole_id", "sample_id", "from", "to") if f not in by_field]
    if missing:
        return {}, f"File has no column for {', '.join(missing)}"
    text = {f: (raw.get(m["source"]) or "").strip() for f, m in by_field.items()}
    hole, sample = hole_key(text["hole_id"]), text["sample_id"]
    if hole not in holes:
        return {}, f"Hole {text['hole_id'] or '(blank)'} is not in the collar survey"
    if not sample:
        return {}, "Sample ID is blank"
    if sample in samples:
        return {}, f"Sample {sample} is already loaded"
    flags, record = [], {"hole_id": hole, "sample_id": sample}
    try:
        start = round(float(text["from"]) * by_field["from"]["factor"], 2)
        end = round(float(text["to"]) * by_field["to"]["factor"], 2)
    except ValueError:
        return {}, "Depth is not a number"
    if not 0 <= start < end:
        return {}, f"Depth from {start:g} m to {end:g} m is not a valid interval"
    for a, b in intervals.get(hole, []):
        if start < b - 0.01 and a < end - 0.01:
            return {}, f"Overlaps the loaded interval {a:g} to {b:g} m in {hole}"
    record.update(from_m=start, to_m=end)
    for element in ELEMENTS:
        value = text.get(element, "")
        if not value:
            continue
        below = value.startswith("<")
        try:
            number = float(value.lstrip("<").replace(",", ""))
        except ValueError:
            return {}, f"{element.title()} value {value!r} is not a number"
        pct = number * by_field[element]["factor"] * (0.5 if below else 1)
        if not 0 <= pct <= 60:
            return {}, f"{element.title()} of {pct:g} % is not physically plausible for a rock sample"
        if below:
            flags.append(f"{element.title()} below detection, stored as half the limit")
        record[f"{element}_pct"] = round(pct, 5)
    record["flags"] = "; ".join(flags)
    return record, ""
