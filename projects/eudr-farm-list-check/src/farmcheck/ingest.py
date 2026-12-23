"""Turn one raw CSV row from a customer into a typed farm record, noting every change made."""

import csv
import io
import re

COLUMNS = ("farmer_ref", "country", "area_ha", "latitude", "longitude", "polygon")
BOUNDS = {  # lon_min, lat_min, lon_max, lat_max
    "CO": (-79.1, -4.3, -66.8, 12.6),
    "HN": (-89.4, 12.9, -83.1, 16.6),
    "ET": (32.9, 3.4, 48.0, 14.9),
    "PE": (-81.4, -18.4, -68.6, -0.03),
}
MAX_ROWS = 200
MAX_VERTICES = 500
NUMBER = re.compile(r"-?\d{1,3}(?:\.\d{1,15})?")


class BadList(ValueError):
    pass


def read_csv(text):
    reader = csv.DictReader(io.StringIO(text.strip()))
    header = [h.strip().lower() for h in (reader.fieldnames or [])]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise BadList("The first line must name these columns: " + ", ".join(COLUMNS))
    reader.fieldnames = header
    rows = [{c: (r.get(c) or "").strip() for c in COLUMNS} for r in reader]
    if not rows:
        raise BadList("The list has a header but no farms.")
    if len(rows) > MAX_ROWS:
        raise BadList(f"This demo takes at most {MAX_ROWS} farms per list.")
    return rows


def _number(text, notes):
    if "," in text:
        text = text.replace(",", ".")
        notes.add("comma decimals read as points")
    if not NUMBER.fullmatch(text):
        raise ValueError(f"'{text[:20]}' is not a coordinate")
    return text


def _inside(country, lon, lat):
    box = BOUNDS.get(country)
    return bool(box) and box[0] <= lon <= box[2] and box[1] <= lat <= box[3]


def parse_row(raw):
    """Polygon cells are 'lat lon; lat lon; ...', the same order as the point columns."""
    notes = set()
    country = raw["country"].upper()
    out = {"farmer_ref": raw["farmer_ref"][:40] or "(blank)", "country": country[:8], "area_ha": None,
           "wkt": None, "decimals": None, "error": None}
    try:
        if raw["area_ha"]:
            area = float(_number(raw["area_ha"], notes))
            if not 0 < area <= 1000:
                raise ValueError("area_ha must be between 0 and 1000")
            out["area_ha"] = area
        if raw["polygon"]:
            pairs = [p.split() for p in raw["polygon"].split(";") if p.strip()]
            if any(len(p) != 2 for p in pairs):
                raise ValueError("polygon must be 'lat lon; lat lon; ...'")
        elif raw["latitude"] and raw["longitude"]:
            pairs = [[raw["latitude"], raw["longitude"]]]
        else:
            raise ValueError("no point and no polygon")
        if len(pairs) > MAX_VERTICES:
            raise ValueError("too many polygon corners")
        texts = [(_number(a, notes), _number(b, notes)) for a, b in pairs]
        coords = [(float(lon), float(lat)) for lat, lon in texts]
        if not any(_inside(country, *c) for c in coords) and all(_inside(country, y, x) for x, y in coords):
            coords = [(y, x) for x, y in coords]
            notes.add("latitude and longitude were swapped, put back")
        if any(abs(x) > 180 or abs(y) > 90 for x, y in coords):
            raise ValueError("coordinates are off the globe")
        out["decimals"] = min(len(n.partition(".")[2]) for pair in texts for n in pair)
        if raw["polygon"]:
            if coords[0] != coords[-1]:
                coords.append(coords[0])
                notes.add("open polygon ring closed")
            if len(coords) < 4:
                raise ValueError("a polygon needs at least 3 corners")
            out["wkt"] = "POLYGON((" + ",".join(f"{x} {y}" for x, y in coords) + "))"
        else:
            out["wkt"] = f"POINT({coords[0][0]} {coords[0][1]})"
    except ValueError as e:
        out["error"] = str(e)
        out["decimals"] = None
    out["transforms"] = sorted(notes)
    return out
