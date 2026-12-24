-- One row per crew and day, joined from the exports. The same views can feed a Power BI dataset.
CREATE TABLE calendar (event TEXT, crew TEXT, job TEXT, start TEXT, end TEXT, version INTEGER);
CREATE TABLE jobs (job TEXT, name TEXT, state TEXT, lat REAL, lon REAL, tons REAL, ready TEXT);
CREATE TABLE tons_log (date TEXT, crew TEXT, job TEXT, tons REAL);
CREATE TABLE machines (crew TEXT, serial TEXT, model TEXT);
CREATE TABLE readings (serial TEXT, date TEXT, meter REAL, idle_hours REAL, lat REAL, lon REAL);

-- An hour meter cannot run backwards. Such a reading is left out, so the next day is not counted twice.
CREATE VIEW checked_reading AS
SELECT *, COALESCE(meter < MAX(meter) OVER earlier, 0) AS backwards
FROM readings
WINDOW earlier AS (PARTITION BY serial ORDER BY date ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING);

CREATE VIEW run_day AS
SELECT serial, date, idle_hours, lat, lon, meter,
       meter - LAG(meter) OVER w AS run_hours,
       LAG(date) OVER w AS since
FROM checked_reading WHERE NOT backwards
WINDOW w AS (PARTITION BY serial ORDER BY date);

CREATE VIEW crew_day AS
SELECT m.crew, r.date, r.since, r.run_hours, r.idle_hours, r.lat, r.lon, r.meter,
       (SELECT SUM(t.tons) FROM tons_log t WHERE t.crew = m.crew AND t.date = r.date) AS tons,
       (SELECT c.job FROM calendar c WHERE c.crew = m.crew AND r.date BETWEEN c.start AND c.end
        ORDER BY c.start DESC LIMIT 1) AS calendar_job
FROM machines m JOIN run_day r ON r.serial = m.serial;

CREATE VIEW job_progress AS
SELECT j.job, j.tons AS contracted, COALESCE(SUM(t.tons), 0) AS crushed, MAX(t.date) AS last_logged
FROM jobs j LEFT JOIN tons_log t ON t.job = j.job GROUP BY j.job;
