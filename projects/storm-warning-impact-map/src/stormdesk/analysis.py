"""Spatial questions, answered by PostGIS. Distances and areas use geography (metres on the ellipsoid)."""

import json

from . import scenario as sc

MAX_AREA_KM2 = 6000.0
MPH_TO_MPS = 0.44704


class BadArea(ValueError):
    pass


def polygon_wkt(ring: list[list[float]]) -> str:
    points = [(float(x), float(y)) for x, y in ring]
    if points and points[0] == points[-1]:
        points = points[:-1]
    if len(set(points)) < 3:
        raise BadArea("A warning area needs at least 3 different corners.")
    if any(not (-180 <= x <= 180 and -90 <= y <= 90) for x, y in points):
        raise BadArea("A corner is not a valid longitude and latitude.")
    return "POLYGON((" + ", ".join(f"{x} {y}" for x, y in [*points, points[0]]) + "))"


def validate(conn, ring) -> tuple[str, float]:
    wkt = polygon_wkt(ring)
    row = conn.execute(
        """SELECT ST_IsValid(g) AS valid,
                  CASE WHEN ST_IsValid(g) THEN ST_Area(g::geography) / 1e6 END AS km2,
                  CASE WHEN ST_IsValid(g) THEN
                    ST_Intersects(g, (SELECT ST_Union(geom) FROM counties)) END AS in_region
           FROM (SELECT ST_GeomFromText(%s, 4326) AS g) t""", (wkt,)).fetchone()
    if not row["valid"]:
        raise BadArea("The edges of the area cross each other. Draw the corners in order around the area.")
    if not row["in_region"]:
        raise BadArea("The area is outside the forecast region.")
    if row["km2"] > MAX_AREA_KM2:
        raise BadArea(f"The area is {row['km2']:,.0f} km²; the limit is {MAX_AREA_KM2:,.0f} km².")
    return wkt, row["km2"]


def impact(conn, hazard: str, ring, step: int) -> dict:
    wkt, km2 = validate(conn, ring)
    counties = conn.execute(
        """WITH a AS (SELECT ST_GeomFromText(%s, 4326) AS g)
           SELECT name, population,
                  ST_Area(ST_Intersection(geom, a.g)::geography) / ST_Area(geom::geography) AS share
           FROM counties, a WHERE ST_Intersects(geom, a.g) ORDER BY name""", (wkt,)).fetchall()
    counties = [{"name": c["name"], "share": round(c["share"], 3), "people": round(c["population"] * c["share"])}
                for c in counties if c["share"] >= 0.005]
    sites = conn.execute(
        """SELECT s.name, s.kind, ST_Distance(s.geom::geography, c.geom::geography) AS metres,
                  c.speed_mph
           FROM sites s, cell c
           WHERE c.step = %s AND ST_Intersects(s.geom, ST_GeomFromText(%s, 4326))
           ORDER BY s.name""", (step, wkt)).fetchall()
    out = []
    for s in sites:
        arrives = None
        if hazard == "storm":
            arrives = round(s["metres"] / (s["speed_mph"] * MPH_TO_MPS) / 60)
        out.append({"name": s["name"], "kind": s["kind"], "arrives_min": arrives})
    if hazard == "storm":
        out.sort(key=lambda s: s["arrives_min"])
    gauges = conn.execute("SELECT id FROM gauges WHERE ST_Intersects(geom, ST_GeomFromText(%s, 4326)) ORDER BY id",
                          (wkt,)).fetchall()
    return {"km2": round(km2), "people": sum(c["people"] for c in counties), "counties": counties,
            "sites": out, "gauges": [g["id"] for g in gauges]}


def suggest(conn, hazard: str, step: int) -> dict:
    """A starting area for the forecaster to accept or redraw."""
    if hazard == "flood":
        # From the first gauge at action stage to the next gauge downstream of the last one.
        row = conn.execute(
            """WITH now AS (
                 SELECT g.river_order AS o FROM gauges g JOIN readings r ON r.gauge_id = g.id AND r.step = %s
                 WHERE r.stage_ft >= g.action_ft),
               span AS (SELECT min(o) AS a, max(o) + 1 AS b FROM now),
               ends AS (
                 SELECT ST_LineLocatePoint(rv.geom, g.geom) AS f FROM gauges g, rivers rv, span
                 WHERE g.river_order BETWEEN span.a AND span.b)
               SELECT ST_AsGeoJSON(ST_SimplifyPreserveTopology(
                        ST_Buffer(ST_LineSubstring(rv.geom, greatest(min(f) - 0.04, 0), max(f))::geography,
                                  5000, 'quad_segs=1')::geometry, 0.01)) AS g
               FROM rivers rv, ends GROUP BY rv.geom""", (step,)).fetchone()
        why = "River corridor, 5 km each side, from the gauges at action stage to the next gauge downstream."
        if not row:
            return {"ring": None, "why": "No gauge is at action stage yet. Press Receive next readings."}
    else:
        row = conn.execute(
            """WITH c AS (SELECT * FROM cell WHERE step = %s),
               path AS (SELECT ST_MakeLine(geom,
                          ST_Project(geom::geography, speed_mph * %s * 3600 * 0.75, radians(heading_deg))::geometry
                        ) AS l FROM c WHERE gust_mph >= 58)
               SELECT ST_AsGeoJSON(ST_SimplifyPreserveTopology(
                        ST_Buffer(l::geography, 9000, 'quad_segs=1')::geometry, 0.01)) AS g FROM path""",
            (step, MPH_TO_MPS)).fetchone()
        why = "Path of the storm cell for the next 45 minutes, 9 km each side."
        if not row:
            return {"ring": None, "why": "The storm cell is below the 58 mph severe threshold."}
    ring = json.loads(row["g"])["coordinates"][0]
    return {"ring": [[round(x, 4), round(y, 4)] for x, y in ring], "why": why}


def overlap(conn, hazard: str, wkt: str, step: int) -> dict | None:
    """An active warning of the same hazard already covering most of this area."""
    return conn.execute(
        """SELECT id, share FROM (
             SELECT id, ST_Area(ST_Intersection(geom, a.g)::geography) / ST_Area(a.g::geography) AS share
             FROM warnings, (SELECT ST_GeomFromText(%s, 4326) AS g) a
             WHERE hazard = %s AND NOT cancelled AND expires_step > %s AND ST_Intersects(geom, a.g)) t
           WHERE share > 0.5 ORDER BY share DESC LIMIT 1""", (wkt, hazard, step)).fetchone()


def warnings(conn, step: int) -> list[dict]:
    rows = conn.execute(
        "SELECT id, hazard, issued_step, expires_step, cancelled, ST_AsGeoJSON(geom) AS g FROM warnings ORDER BY id DESC"
    ).fetchall()
    out = []
    for w in rows:
        ring = json.loads(w["g"])["coordinates"][0]
        status = "cancelled" if w["cancelled"] else "expired" if step >= w["expires_step"] else "active"
        hit = impact(conn, w["hazard"], ring, step)
        out.append({"id": w["id"], "hazard": w["hazard"], "status": status, "ring": ring,
                    "issued": sc.clock(w["issued_step"]), "expires": sc.clock(w["expires_step"]),
                    "people": hit["people"], "sites": len(hit["sites"]),
                    "counties": [c["name"] for c in hit["counties"]]})
    return out
