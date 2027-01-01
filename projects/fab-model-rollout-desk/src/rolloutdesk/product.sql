-- The product's scorer, as it runs in the database at the fab.
-- Sections are split on the "-- name:" lines. :samples is 60 in release 8.3.

-- name: schema
CREATE TABLE wafer (id INTEGER PRIMARY KEY, fab TEXT NOT NULL, lot TEXT NOT NULL, label TEXT NOT NULL,
                    setup INTEGER NOT NULL, bad INTEGER NOT NULL, fault TEXT NOT NULL);
CREATE INDEX wafer_fab ON wafer (fab);
CREATE TABLE trace (wafer INTEGER NOT NULL REFERENCES wafer, n INTEGER NOT NULL, t REAL NOT NULL,
                    step TEXT NOT NULL, pressure REAL NOT NULL, reflected REAL NOT NULL, helium REAL NOT NULL,
                    PRIMARY KEY (wafer, n)) WITHOUT ROWID;
CREATE TABLE feature (cut TEXT NOT NULL, wafer INTEGER NOT NULL, f INTEGER NOT NULL, x REAL NOT NULL,
                      PRIMARY KEY (cut, wafer, f)) WITHOUT ROWID;
CREATE TABLE centre (model TEXT NOT NULL, f INTEGER NOT NULL, m REAL NOT NULL, PRIMARY KEY (model, f));
CREATE TABLE inverse (model TEXT NOT NULL, f INTEGER NOT NULL, g INTEGER NOT NULL, p REAL NOT NULL,
                      PRIMARY KEY (model, f, g));
CREATE TABLE today_limit (fab TEXT PRIMARY KEY, setpoint REAL NOT NULL, pressure REAL NOT NULL,
                          reflected REAL NOT NULL);

-- name: window_as_shipped
-- Takes a fixed number of readings from the first one of the main etch.
SELECT s.wafer, s.pressure, s.reflected, s.helium FROM trace s
JOIN (SELECT wafer, MIN(n) AS first FROM trace WHERE step = 'main etch' GROUP BY wafer) e ON e.wafer = s.wafer
WHERE s.n BETWEEN e.first AND e.first + 59

-- name: window_fixed
-- Takes every reading the tool logged under the step name, at any sampling rate.
SELECT s.wafer, s.pressure, s.reflected, s.helium FROM trace s
WHERE s.step = 'main etch'

-- name: features
INSERT INTO feature
WITH cut AS ({window}),
stats AS (SELECT wafer, COUNT(*) AS n,
                 AVG(pressure) AS mp, AVG(reflected) AS mr, AVG(helium) AS mh,
                 AVG(pressure * pressure) AS sp, AVG(reflected * reflected) AS sr, AVG(helium * helium) AS sh
          FROM cut GROUP BY wafer)
SELECT :cut, wafer, 0, mp FROM stats UNION ALL
SELECT :cut, wafer, 1, SQRT((sp - mp * mp) * n / (n - 1)) FROM stats UNION ALL
SELECT :cut, wafer, 2, mr FROM stats UNION ALL
SELECT :cut, wafer, 3, SQRT((sr - mr * mr) * n / (n - 1)) FROM stats UNION ALL
SELECT :cut, wafer, 4, mh FROM stats UNION ALL
SELECT :cut, wafer, 5, SQRT((sh - mh * mh) * n / (n - 1)) FROM stats

-- name: score
SELECT a.wafer, SUM((a.x - ca.m) * i.p * (b.x - cb.m)) AS score
FROM wafer w
JOIN feature a ON a.cut = :cut AND a.wafer = w.id
JOIN feature b ON b.cut = :cut AND b.wafer = w.id
JOIN centre ca ON ca.model = :model AND ca.f = a.f
JOIN centre cb ON cb.model = :model AND cb.f = b.f
JOIN inverse i ON i.model = :model AND i.f = a.f AND i.g = b.f
WHERE w.fab = :fab
GROUP BY a.wafer ORDER BY a.wafer

-- name: today
SELECT w.id, MAX(s.reflected) > l.reflected OR ABS(AVG(s.pressure) - l.setpoint) > l.pressure AS alarm
FROM wafer w JOIN trace s ON s.wafer = w.id AND s.step = 'main etch'
JOIN today_limit l ON l.fab = w.fab
WHERE w.fab = :fab
GROUP BY w.id ORDER BY w.id
