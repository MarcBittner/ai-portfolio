"""Data sets on request: one filter, used by the screen, the API and the download."""
import csv
import io
import json
import math
import zipfile

from .geo import ZONE, to_lonlat
from .models import Hole, Interval, Rejected, SourceFile

ELEMENTS = {"cu": "copper", "co": "cobalt", "ni": "nickel"}
NUMBERS = ("min_pct", "min_depth", "max_depth", "west", "east", "south", "north")


def clean(params) -> dict:
    spec = {"element": params.get("element") or "cu", "prospect": params.get("prospect") or ""}
    if spec["element"] not in ELEMENTS:
        raise ValueError("element must be cu, co or ni")
    for key in NUMBERS:
        value = params.get(key)
        if value not in (None, ""):
            number = float(value)
            if not math.isfinite(number) or number < 0:
                raise ValueError(f"{key} must be a positive number")
            spec[key] = number
    return spec


def matches(spec: dict):
    element = f"{spec['element']}_pct"
    q = Interval.objects.select_related("hole", "source").filter(**{f"{element}__isnull": False})
    lookups = {"min_pct": f"{element}__gte", "min_depth": "from_m__gte", "max_depth": "to_m__lte",
               "west": "hole__easting__gte", "east": "hole__easting__lte",
               "south": "hole__northing__gte", "north": "hole__northing__lte"}
    q = q.filter(**{lookup: spec[key] for key, lookup in lookups.items() if key in spec})
    if spec["prospect"]:
        q = q.filter(hole__prospect=spec["prospect"])
    return q.order_by("hole__hole_id", "from_m")


def summary(spec: dict) -> dict:
    element = f"{spec['element']}_pct"
    rows = list(matches(spec))
    best, metres, weighted = {}, 0.0, 0.0
    for i in rows:
        grade, length = getattr(i, element), i.to_m - i.from_m
        best[i.hole.hole_id] = max(best.get(i.hole.hole_id, 0), grade)
        metres += length
        weighted += grade * length
    waiting = [s.name for s in SourceFile.objects.filter(loaded=False)]
    return {"spec": spec, "intervals": len(rows), "holes": len(best), "metres": round(metres, 1),
            "mean_pct": round(weighted / metres, 3) if metres else None, "best": best,
            "held_rows": Rejected.objects.count(), "waiting_files": waiting,
            "rows": [record(i) for i in rows[:25]]}


def record(i: Interval) -> dict:
    return {"hole_id": i.hole.hole_id, "from_m": i.from_m, "to_m": i.to_m, "sample_id": i.sample_id,
            "cu_pct": i.cu_pct, "co_pct": i.co_pct, "ni_pct": i.ni_pct,
            "source_file": i.source.name, "source_row": i.row, "flags": i.flags}


def _csv(rows: list[dict], fields: list[str]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fields)
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def bundle(spec: dict) -> bytes:
    info = summary(spec)
    rows = [record(i) for i in matches(spec)]
    holes = list(Hole.objects.filter(hole_id__in=info["best"]).order_by("hole_id"))
    collars, features = [], []
    for h in holes:
        lon, lat = to_lonlat(h.easting, h.northing)
        collars.append({"hole_id": h.hole_id, "prospect": h.prospect, "easting": h.easting, "northing": h.northing,
                        "utm_zone": f"{ZONE}S", "longitude": lon, "latitude": lat})
        features.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
                         "properties": {"hole_id": h.hole_id, "prospect": h.prospect,
                                        f"best_{spec['element']}_pct": info["best"][h.hole_id]}})
    readme = (f"# Data set\n\nFilter: {json.dumps(spec)}\n\n{info['intervals']} intervals in {info['holes']} holes, "
              f"{info['metres']} m. Grades are percent, depths are metres down hole.\n"
              "Every interval names the lab file and row it came from.\n\n"
              f"Not in this data set: {info['held_rows']} rows held by checks, and these files not yet loaded: "
              f"{', '.join(info['waiting_files']) or 'none'}.\n")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.md", readme)
        z.writestr("intervals.csv", _csv(rows, ["hole_id", "from_m", "to_m", "sample_id", "cu_pct", "co_pct",
                                                "ni_pct", "source_file", "source_row", "flags"]))
        z.writestr("collars.csv", _csv(collars, ["hole_id", "prospect", "easting", "northing", "utm_zone",
                                                 "longitude", "latitude"]))
        z.writestr("holes.geojson", json.dumps({"type": "FeatureCollection", "features": features}, indent=1))
    return out.getvalue()
