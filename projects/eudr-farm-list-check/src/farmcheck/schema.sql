CREATE EXTENSION IF NOT EXISTS postgis;

DROP TABLE IF EXISTS results, farms, farm_lists, detections, countries, rule_sets CASCADE;

CREATE TABLE rule_sets (
  id text PRIMARY KEY,
  label text NOT NULL,
  cutoff date NOT NULL,
  min_decimals int NOT NULL,
  polygon_over_ha numeric NOT NULL,
  area_tolerance_pct numeric NOT NULL,
  overlap_tolerance_pct numeric NOT NULL,
  point_radius_factor numeric NOT NULL
);

CREATE TABLE countries (code text PRIMARY KEY, bounds geometry(Polygon, 4326) NOT NULL);

CREATE TABLE detections (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  detected_on date NOT NULL,
  geom geometry(Polygon, 4326) NOT NULL
);

CREATE TABLE farm_lists (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL,
  sample boolean NOT NULL DEFAULT false
);

CREATE TABLE farms (
  list_id bigint NOT NULL REFERENCES farm_lists ON DELETE CASCADE,
  row_no int NOT NULL,
  farmer_ref text NOT NULL,
  country text NOT NULL,
  area_ha numeric,
  raw jsonb NOT NULL,
  transforms text[] NOT NULL,
  parse_error text,
  decimals int,
  geom geometry(Geometry, 4326),
  PRIMARY KEY (list_id, row_no)
);
CREATE INDEX farms_geom_gist ON farms USING gist (geom);

CREATE TABLE results (
  list_id bigint NOT NULL,
  rule_id text NOT NULL REFERENCES rule_sets,
  row_no int NOT NULL,
  verdict text NOT NULL,
  checks jsonb NOT NULL,
  PRIMARY KEY (list_id, rule_id, row_no),
  FOREIGN KEY (list_id, row_no) REFERENCES farms ON DELETE CASCADE
);

-- The ground a farm covers: its polygon, or for a point a circle of the declared area.
CREATE OR REPLACE FUNCTION farm_footprint(g geometry, area_ha numeric, factor numeric)
RETURNS geometry LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN g IS NULL THEN NULL
    WHEN GeometryType(g) = 'POINT' THEN
      ST_Buffer(g::geography, sqrt(coalesce(area_ha, 1) * 10000 / pi()) * factor)::geometry
    ELSE ST_MakeValid(g)
  END
$$;

CREATE OR REPLACE FUNCTION check_farm_list(p_list bigint, p_rules text)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE r rule_sets%ROWTYPE;
BEGIN
  SELECT * INTO STRICT r FROM rule_sets WHERE id = p_rules;
  DELETE FROM results WHERE list_id = p_list AND rule_id = p_rules;

  INSERT INTO results (list_id, rule_id, row_no, verdict, checks)
  WITH f AS MATERIALIZED (
    SELECT farms.*, farm_footprint(geom, area_ha, r.point_radius_factor) AS shape
    FROM farms WHERE list_id = p_list
  ),
  checks AS (
    SELECT f.row_no, c.ord, c.code, c.label, c.status, c.detail
    FROM f
    LEFT JOIN countries k ON k.code = f.country
    LEFT JOIN LATERAL (
      SELECT o.row_no AS other,
             round((100 * ST_Area(ST_Intersection(f.shape, o.shape)::geography)
                    / nullif(least(ST_Area(f.shape::geography), ST_Area(o.shape::geography)), 0))::numeric, 1) AS pct
      FROM f o
      WHERE o.row_no <> f.row_no AND ST_Intersects(f.shape, o.shape)
      ORDER BY pct DESC NULLS LAST, o.row_no LIMIT 1
    ) ov ON true
    LEFT JOIN LATERAL (
      SELECT count(*) FILTER (WHERE d.detected_on > r.cutoff) AS after_n,
             count(*) FILTER (WHERE d.detected_on <= r.cutoff) AS before_n,
             min(d.detected_on) FILTER (WHERE d.detected_on > r.cutoff) AS first_after,
             max(d.detected_on) FILTER (WHERE d.detected_on <= r.cutoff) AS last_before
      FROM detections d WHERE ST_Intersects(d.geom, f.shape)
    ) det ON true
    CROSS JOIN LATERAL (VALUES
      (1, 'readable', 'Row can be read',
        CASE WHEN f.geom IS NULL THEN 'fix' ELSE 'pass' END,
        coalesce(f.parse_error, 'coordinates parsed')),
      (2, 'geometry', 'Shape is valid',
        CASE WHEN f.geom IS NULL THEN 'skip' WHEN ST_IsValid(f.geom) THEN 'pass' ELSE 'fix' END,
        CASE WHEN f.geom IS NULL THEN 'no shape' WHEN ST_IsValid(f.geom) THEN initcap(GeometryType(f.geom))
             ELSE ST_IsValidReason(f.geom) END),
      (3, 'country', 'Inside the stated country',
        CASE WHEN f.geom IS NULL THEN 'skip' WHEN k.code IS NOT NULL AND ST_Covers(k.bounds, f.geom) THEN 'pass' ELSE 'fix' END,
        CASE WHEN k.code IS NULL THEN 'unknown country code ' || f.country
             WHEN f.geom IS NULL THEN 'no shape'
             WHEN ST_Covers(k.bounds, f.geom) THEN f.country ELSE 'outside ' || f.country END),
      (4, 'precision', 'Coordinate precision',
        CASE WHEN f.decimals IS NULL THEN 'skip' WHEN f.decimals >= r.min_decimals THEN 'pass' ELSE 'fix' END,
        coalesce(f.decimals || ' decimal places, ' || r.min_decimals || ' needed', 'no coordinates')),
      (5, 'polygon', 'Polygon for large plots',
        CASE WHEN f.geom IS NULL THEN 'skip'
             WHEN GeometryType(f.geom) = 'POINT' AND f.area_ha IS NULL THEN 'fix'
             WHEN GeometryType(f.geom) = 'POINT' AND f.area_ha > r.polygon_over_ha THEN 'fix' ELSE 'pass' END,
        CASE WHEN f.geom IS NULL THEN 'no shape'
             WHEN GeometryType(f.geom) <> 'POINT' THEN 'polygon supplied'
             WHEN f.area_ha IS NULL THEN 'point with no declared area'
             ELSE 'point, ' || f.area_ha || ' ha declared, polygon needed over ' || r.polygon_over_ha || ' ha' END),
      (6, 'area', 'Declared area matches shape',
        CASE WHEN f.geom IS NULL OR GeometryType(f.geom) <> 'POLYGON' OR f.area_ha IS NULL OR NOT ST_IsValid(f.geom) THEN 'skip'
             WHEN abs(ST_Area(f.geom::geography) / 10000 - f.area_ha) <= f.area_ha * r.area_tolerance_pct / 100 THEN 'pass'
             ELSE 'fix' END,
        CASE WHEN f.geom IS NULL OR GeometryType(f.geom) <> 'POLYGON' OR NOT ST_IsValid(f.geom) THEN 'no measurable polygon'
             ELSE round((ST_Area(f.geom::geography) / 10000)::numeric, 2) || ' ha measured, '
                  || coalesce(f.area_ha::text, 'no area') || ' ha declared, ' || r.area_tolerance_pct || '% allowed' END),
      (7, 'overlap', 'Overlap with other farms',
        CASE WHEN f.geom IS NULL THEN 'skip' WHEN coalesce(ov.pct, 0) <= r.overlap_tolerance_pct THEN 'pass' ELSE 'fix' END,
        CASE WHEN coalesce(ov.pct, 0) = 0 THEN 'no overlap'
             ELSE ov.pct || '% shared with row ' || ov.other || ', ' || r.overlap_tolerance_pct || '% allowed' END),
      (8, 'deforestation', 'Forest loss after ' || to_char(r.cutoff, 'DD Mon YYYY'),
        CASE WHEN f.geom IS NULL THEN 'skip' WHEN det.after_n > 0 THEN 'flag' ELSE 'pass' END,
        CASE WHEN f.geom IS NULL THEN 'not checked until the row is fixed'
             WHEN det.after_n > 0 THEN det.after_n || ' detection(s) touch the plot, first on ' || det.first_after
             WHEN det.before_n > 0 THEN 'only loss before the cut-off (' || det.last_before || '), which does not count'
             ELSE 'no detections' END)
    ) AS c(ord, code, label, status, detail)
  )
  SELECT p_list, p_rules, row_no,
         CASE WHEN bool_or(status = 'flag') THEN 'flagged' WHEN bool_or(status = 'fix') THEN 'needs_fix' ELSE 'ready' END,
         jsonb_agg(jsonb_build_object('code', code, 'label', label, 'status', status, 'detail', detail) ORDER BY ord)
  FROM checks GROUP BY row_no;
END
$$;
