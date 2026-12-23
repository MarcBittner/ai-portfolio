-- Feature table: one row per parcel, using only what is known when it leaves the depot
-- (scan_delay_min is recorded on the road and is here so the gate that rejects it can be shown).
CREATE VIEW order_features AS
SELECT
  p.parcel_id,
  p.week,
  p.region,
  p.distance_km,
  p.stops_before,
  p.load_factor,
  CASE WHEN p.hub = 'North Cross' THEN 1 ELSE 0 END AS new_hub,
  p.distance_km * CASE WHEN p.hub = 'North Cross' THEN 1 ELSE 0 END AS new_hub_km,
  AVG(p.late) OVER (
    PARTITION BY p.region ORDER BY p.week RANGE BETWEEN 4 PRECEDING AND 1 PRECEDING
  ) AS region_late_rate_4w,
  p.scan_delay_min,
  p.late
FROM parcels p;
