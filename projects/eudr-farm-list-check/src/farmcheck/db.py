import json
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import ingest, sample

RULES = [
    ("current", "Current rules", "2020-12-31", 6, 4, 25, 10, 1.0),
    ("draft", "Draft update (invented, stricter)", "2020-12-31", 6, 4, 10, 1, 1.6),
]
SAMPLE_NAME = "Sample cooperative list (18 farms)"
KEEP_UPLOADS = 20
BACKGROUND_DETECTIONS = 30000


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def init():
    """Rebuild the demo database from scratch."""
    with connect() as db:
        db.execute(Path(__file__).with_name("schema.sql").read_text())
        with db.cursor() as cur:
            cur.executemany("INSERT INTO rule_sets VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", RULES)
            for code, box in ingest.BOUNDS.items():
                cur.execute("INSERT INTO countries VALUES (%s, ST_MakeEnvelope(%s,%s,%s,%s,4326))", (code, *box))
            for day, lat, lon, ha in sample.planted_detections():
                half = (ha * 10000) ** 0.5 / 2
                cur.execute(
                    "INSERT INTO detections (detected_on, geom) VALUES (%s, ST_Envelope(ST_Buffer("
                    "ST_MakePoint(%s,%s)::geography, %s)::geometry))", (day, lon, lat, half))
        # Scattered well away from the sample farms, so the index has something to skip.
        db.execute("SELECT setseed(0.42)")
        db.execute(
            "INSERT INTO detections (detected_on, geom) "
            "SELECT date '2018-01-01' + (random() * 2500)::int, ST_Expand(ST_SetSRID(ST_MakePoint(x, y), 4326), 0.0004) "
            "FROM (SELECT -77 + random() * 3 AS x, 1 + random() * 6 AS y FROM generate_series(1, %s)) p "
            "WHERE NOT (x BETWEEN -75.73 AND -75.63 AND y BETWEEN 4.77 AND 4.87)", (BACKGROUND_DETECTIONS,))
        db.execute("CREATE INDEX detections_geom_gist ON detections USING gist (geom)")
        db.execute("ANALYZE")
        add_list(db, SAMPLE_NAME, sample.sample_csv(), is_sample=True)


def add_list(db, name, text, is_sample=False):
    rows = ingest.read_csv(text)
    list_id = db.execute("INSERT INTO farm_lists (name, sample) VALUES (%s,%s) RETURNING id",
                         (name, is_sample)).fetchone()["id"]
    with db.cursor() as cur:
        for n, raw in enumerate(rows, 1):
            p = ingest.parse_row(raw)
            cur.execute(
                "INSERT INTO farms VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s, ST_GeomFromText(%s, 4326))",
                (list_id, n, p["farmer_ref"], p["country"], p["area_ha"], json.dumps(raw), p["transforms"],
                 p["error"], p["decimals"], p["wkt"]))
    for rule in RULES:
        db.execute("SELECT check_farm_list(%s, %s)", (list_id, rule[0]))
    db.execute("DELETE FROM farm_lists WHERE NOT sample AND id NOT IN "
               "(SELECT id FROM farm_lists WHERE NOT sample ORDER BY id DESC LIMIT %s)", (KEEP_UPLOADS,))
    return list_id


def report(db, list_id, rule_id):
    meta = db.execute("SELECT id, name FROM farm_lists WHERE id = %s", (list_id,)).fetchone()
    if not meta:
        return None
    rows = db.execute(
        "SELECT f.row_no, f.farmer_ref, f.country, f.area_ha::float AS area_ha, f.transforms, r.verdict, r.checks, "
        "       b.verdict AS current_verdict "
        "FROM farms f "
        "JOIN results r ON r.list_id = f.list_id AND r.row_no = f.row_no AND r.rule_id = %s "
        "JOIN results b ON b.list_id = f.list_id AND b.row_no = f.row_no AND b.rule_id = 'current' "
        "WHERE f.list_id = %s ORDER BY f.row_no", (rule_id, list_id)).fetchall()
    counts = {v: sum(r["verdict"] == v for r in rows) for v in ("ready", "needs_fix", "flagged")}
    return {**meta, "rules": rule_id, "counts": counts, "farms": rows}


def trace(db, list_id, row_no, rule_id):
    row = db.execute(
        "SELECT f.row_no, f.farmer_ref, f.raw, f.transforms, r.verdict, r.checks, c.cutoff::text AS cutoff, "
        "       ST_AsGeoJSON(farm_footprint(f.geom, f.area_ha, c.point_radius_factor)) AS shape, "
        "       GeometryType(f.geom) AS kind "
        "FROM farms f JOIN results r USING (list_id, row_no) JOIN rule_sets c ON c.id = r.rule_id "
        "WHERE f.list_id = %s AND f.row_no = %s AND r.rule_id = %s", (list_id, row_no, rule_id)).fetchone()
    if not row:
        return None
    shape = row.pop("shape")
    row["shape"] = json.loads(shape) if shape else None
    row["detections"], row["neighbours"] = [], []
    if shape:
        near = db.execute(
            "SELECT d.detected_on::text AS detected_on, ST_AsGeoJSON(d.geom) AS shape, "
            "       ST_Intersects(d.geom, s.g) AS touches, d.detected_on > %s::date AS after_cutoff, "
            "       round(ST_Distance(d.geom::geography, s.g::geography))::int AS metres "
            "FROM (SELECT ST_GeomFromGeoJSON(%s) AS g) s "
            "JOIN detections d ON d.geom && ST_Expand(s.g, 0.0025) ORDER BY metres, d.detected_on LIMIT 8",
            (row["cutoff"], shape)).fetchall()
        row["detections"] = [{**d, "shape": json.loads(d["shape"])} for d in near]
        others = db.execute(
            "SELECT o.farmer_ref, ST_AsGeoJSON(farm_footprint(o.geom, o.area_ha, 1)) AS shape FROM farms o "
            "WHERE o.list_id = %s AND o.row_no <> %s AND o.geom && ST_Expand(ST_GeomFromGeoJSON(%s), 0.0025)",
            (list_id, row_no, shape)).fetchall()
        row["neighbours"] = [{**o, "shape": json.loads(o["shape"])} for o in others]
    return row


PLAN_SQL = (
    "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "
    "SELECT f.row_no, count(d.id) FROM farms f "
    "JOIN rule_sets c ON c.id = 'current' "
    "JOIN LATERAL (SELECT farm_footprint(f.geom, f.area_ha, c.point_radius_factor) AS g OFFSET 0) s ON true "
    "JOIN detections d ON ST_Intersects(d.geom, s.g) AND d.detected_on > c.cutoff "
    "WHERE f.list_id = %s GROUP BY f.row_no")


def _scan_of(node):
    if node.get("Relation Name") == "detections" or node.get("Index Name") == "detections_geom_gist":
        return node["Node Type"]
    for child in node.get("Plans", []):
        found = _scan_of(child)
        if found:
            return found
    return None


def query_plan(db, list_id):
    """Time the deforestation join with the GiST index, then with index scans switched off."""
    out = {}
    for label, setting in (("with_index", "on"), ("without_index", "off")):
        with db.transaction():
            for name in ("enable_indexscan", "enable_bitmapscan", "enable_indexonlyscan"):
                db.execute("SELECT set_config(%s, %s, true)", (name, setting))
            plan = db.execute(PLAN_SQL, (list_id,)).fetchone()["QUERY PLAN"][0]
        out[label] = {"ms": round(plan["Execution Time"], 1), "scan": _scan_of(plan["Plan"]),
                      "buffers": plan["Plan"].get("Shared Hit Blocks", 0) + plan["Plan"].get("Shared Read Blocks", 0)}
    out["detections"] = db.execute("SELECT count(*) AS n FROM detections").fetchone()["n"]
    return out


if __name__ == "__main__":
    init()
