SET TIME ZONE 'UTC';
SELECT setseed(0.42);

CREATE TABLE sensors (id int PRIMARY KEY, name text NOT NULL, unit text NOT NULL);
INSERT INTO sensors VALUES
  (1, 'Reactor 2 temperature', '°C'), (2, 'Reactor 2 pressure', 'bar'),
  (3, 'Pump A vibration', 'mm/s'), (4, 'Pump B vibration', 'mm/s'),
  (5, 'Pump C vibration', 'mm/s'), (6, 'Pump D vibration', 'mm/s'),
  (7, 'Column reflux flow', 'm³/h'), (8, 'Cooling water temperature', '°C');

-- One reading a minute for 60 days per sensor, written in time order as a historian would.
CREATE TABLE samples (sensor_id int NOT NULL, ts timestamptz NOT NULL, value double precision NOT NULL);
INSERT INTO samples
SELECT s.id, t,
       (ARRAY[182, 11.5, 2.1, 2.3, 1.9, 4.2, 36, 21])[s.id]
       * (1 + 0.05 * sin(extract(epoch FROM t) / 410000 + s.id) + 0.02 * sin(extract(epoch FROM t) / 39000 + 2 * s.id) + 0.03 * (random() - 0.5))
FROM generate_series(timestamptz '2026-10-02 00:00:00+00', timestamptz '2026-11-30 23:59:00+00', interval '1 minute') t
CROSS JOIN sensors s
ORDER BY t, s.id;
CREATE INDEX samples_ts ON samples (ts);

CREATE TABLE samples_by_sensor (LIKE samples);
INSERT INTO samples_by_sensor SELECT * FROM samples;
CREATE INDEX samples_by_sensor_ix ON samples_by_sensor (sensor_id, ts) INCLUDE (value);

CREATE TABLE samples_hourly AS
SELECT sensor_id, date_trunc('hour', ts) AS hour, count(*) AS n, sum(value) AS total, min(value) AS low, max(value) AS high
FROM samples GROUP BY 1, 2 ORDER BY 1, 2;
CREATE INDEX samples_hourly_ix ON samples_hourly (sensor_id, hour);

VACUUM ANALYZE;
