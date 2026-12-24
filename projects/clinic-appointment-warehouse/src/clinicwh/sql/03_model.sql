-- Star schema. Names never leave the landing table; patients are keyed by a salted hash.
CREATE TABLE dim_patient AS
SELECT patient_key(source, patient_id) AS patient_key, source, max(year(birth_date)) AS birth_year
FROM ranked WHERE version = 1
GROUP BY source, patient_id;

CREATE TABLE dim_provider AS
SELECT row_number() OVER (ORDER BY source, provider) AS provider_key, source, provider
FROM (SELECT DISTINCT source, provider FROM ranked WHERE version = 1);

CREATE TABLE fact_appointment AS
SELECT
  patient_key(r.source, r.patient_id) AS patient_key,
  p.provider_key,
  r.source,
  r.appt_at,
  r.booked_at,
  date_diff('day', CAST(r.booked_at AS DATE), CAST(r.appt_at AS DATE)) AS lead_days,
  r.status,
  r.arm,
  year(r.appt_at) - year(r.birth_date) AS age,
  coalesce(count(*) FILTER (WHERE r.status = 'no_show') OVER prior_visits, 0) AS prior_no_shows,
  coalesce(count(*) FILTER (WHERE r.status IN ('no_show', 'attended')) OVER prior_visits, 0) AS prior_visits
FROM ranked r
JOIN dim_provider p ON p.source = r.source AND p.provider = r.provider
WHERE r.version = 1
WINDOW prior_visits AS (
  PARTITION BY r.source, r.patient_id ORDER BY r.appt_at ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING);
