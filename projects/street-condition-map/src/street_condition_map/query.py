"""The only thing a model may produce is a QuerySpec. This module validates one and runs it read-only."""

from collections import Counter
from dataclasses import dataclass, field

from street_condition_map import data, geo

STATUSES = ("any", "open", "new", "resolved")
MAX_RADIUS_M = 1500


class SpecError(ValueError):
    pass


@dataclass
class Spec:
    categories: list[str] = field(default_factory=list)
    status: str = "any"
    district: str | None = None
    landmark: str | None = None
    radius_m: int = 500
    min_confidence: float = 0.0
    min_severity: int = 1

    def as_dict(self) -> dict:
        return {"categories": self.categories, "status": self.status, "district": self.district,
                "landmark": self.landmark, "radius_m": self.radius_m,
                "min_confidence": self.min_confidence, "min_severity": self.min_severity}


def validate(obj) -> Spec:
    if not isinstance(obj, dict):
        raise SpecError("not a JSON object")
    unknown = set(obj) - set(Spec().as_dict()) - {"refuse"}
    if unknown:
        raise SpecError(f"unknown field(s): {', '.join(sorted(unknown))}")
    if obj.get("refuse"):
        raise SpecError("the request asks for something other than reading the map")
    cats = obj.get("categories") or []
    if not isinstance(cats, list) or any(c not in data.CATEGORIES for c in cats):
        raise SpecError("unknown category")
    status = obj.get("status") or "any"
    if status not in STATUSES:
        raise SpecError("unknown status")
    district = obj.get("district") or None
    if district is not None and district not in data.DISTRICTS:
        raise SpecError("unknown district")
    landmark = obj.get("landmark") or None
    if landmark is not None and landmark not in data.LANDMARKS:
        raise SpecError("unknown landmark")
    radius = obj.get("radius_m", 500)
    conf = obj.get("min_confidence", 0.0)
    sev = obj.get("min_severity", 1)
    if not isinstance(radius, (int, float)) or isinstance(radius, bool) or not 50 <= radius <= MAX_RADIUS_M:
        raise SpecError(f"radius_m must be 50..{MAX_RADIUS_M}")
    if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not 0 <= conf <= 1:
        raise SpecError("min_confidence must be 0..1")
    if not isinstance(sev, int) or isinstance(sev, bool) or sev not in (1, 2, 3):
        raise SpecError("min_severity must be 1, 2 or 3")
    return Spec(sorted(set(cats)), status, district, landmark, int(radius), float(conf), sev)


def matches(d: data.Detection, s: Spec) -> bool:
    if s.categories and d.category not in s.categories:
        return False
    if s.status != "any" and d.status != s.status:
        return False
    if s.district and d.district != s.district:
        return False
    if d.confidence < s.min_confidence or d.severity < s.min_severity:
        return False
    if s.landmark:
        _, lx, ly = data.LANDMARKS[s.landmark]
        if geo.dist((d.x, d.y), (lx, ly)) > s.radius_m:
            return False
    return True


def run(s: Spec) -> list[data.Detection]:
    return [d for d in data.DETECTIONS if matches(d, s)]


def hotspots(rows: list[data.Detection], size: float = 160.0, top: int = 3) -> list[dict]:
    cells = Counter(geo.hex_cell(d.x, d.y, size) for d in rows)
    out = []
    for cell, n in cells.most_common(top):
        cx, cy = geo.hex_center(cell, size)
        out.append({"count": n, "district": data.district_of(cx, cy), "x": round(cx), "y": round(cy)})
    return out


def facts(rows: list[data.Detection]) -> dict:
    by_cat = Counter(d.category for d in rows)
    by_dist = Counter(d.district for d in rows)
    top = by_dist.most_common(1)
    return {
        "total": len(rows),
        "by_category": dict(by_cat.most_common()),
        "by_district": dict(by_dist.most_common()),
        "top_district": top[0][0] if top else None,
        "top_district_count": top[0][1] if top else 0,
        "hotspots": hotspots(rows),
        "high_severity": sum(1 for d in rows if d.severity == 3),
    }


def to_sql(s: Spec) -> str:
    """The PostGIS statement this spec stands for in a production schema (shown, not executed)."""
    where = []
    if s.categories:
        where.append("category IN (" + ", ".join(f"'{c}'" for c in s.categories) + ")")
    if s.status == "resolved":
        where.append(f"last_seen_pass < {len(data.PASSES) - 1}")
    elif s.status == "new":
        where.append(f"first_seen_pass = {len(data.PASSES) - 1}")
    elif s.status == "open":
        where.append(f"last_seen_pass = {len(data.PASSES) - 1} AND first_seen_pass < {len(data.PASSES) - 1}")
    if s.district:
        where.append(f"ST_Intersects(geom, (SELECT geom FROM districts WHERE name = '{s.district}'))")
    if s.landmark:
        name = data.LANDMARKS[s.landmark][0]
        where.append("ST_DWithin(geom::geography, "
                     f"(SELECT geom::geography FROM landmarks WHERE name = '{name}'), {s.radius_m})")
    if s.min_confidence > 0:
        where.append(f"confidence >= {s.min_confidence:g}")
    if s.min_severity > 1:
        where.append(f"severity >= {s.min_severity}")
    sql = "SELECT id, category, severity, ST_AsGeoJSON(geom)\nFROM detections"
    if where:
        sql += "\nWHERE " + "\n  AND ".join(where)
    return sql + "\nORDER BY severity DESC;"


def point_json(d: data.Detection) -> dict:
    lat, lon = d.latlon
    return {"id": d.id, "category": d.category, "x": d.x, "y": d.y, "district": d.district,
            "severity": d.severity, "confidence": d.confidence, "status": d.status,
            "lat": round(lat, 5), "lon": round(lon, 5), "first_seen": data.PASSES[d.first_pass]}

