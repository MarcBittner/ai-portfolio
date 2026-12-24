CREATE MACRO deferral(cost, years, rate, growth) AS
  cost * greatest(0, 1 - pow((1 + growth) / (1 + rate), years));

CREATE TABLE settings (discount_rate DOUBLE, cost_growth DOUBLE, deferral_years DOUBLE, reinforce_cost DOUBLE,
  reinforce_years DOUBLE, target_poles DOUBLE, target_date DATE, closed_through DATE, results_days DOUBLE,
  review_date DATE);
CREATE TABLE poles (pole_id VARCHAR PRIMARY KEY, circuit VARCHAR, district VARCHAR, lat DOUBLE, lon DOUBLE,
  result_date DATE);
CREATE TABLE plan (plan_id VARCHAR, pole_id VARCHAR, planned_year INTEGER, cost DOUBLE, reason VARCHAR,
  sent_for_check DATE);
CREATE TABLE orders (order_id VARCHAR PRIMARY KEY, pole_ref VARCHAR, lat DOUBLE, lon DOUBLE, circuit VARCHAR,
  district VARCHAR, planner VARCHAR, order_type VARCHAR, state VARCHAR, changed_date DATE, due_date DATE,
  new_date DATE);
CREATE TABLE matches (order_id VARCHAR PRIMARY KEY, pole_id VARCHAR, how VARCHAR, reason VARCHAR, metres DOUBLE,
  candidates VARCHAR[]);
CREATE TABLE checks (pole_id VARCHAR PRIMARY KEY, decision VARCHAR, measured BOOLEAN, low DOUBLE, high DOUBLE,
  at_least DOUBLE, source VARCHAR);
CREATE TABLE signed (quarter VARCHAR, pole_id VARCHAR, cost DOUBLE, years_moved DOUBLE, used BOOLEAN, booked BOOLEAN);

-- One row for each planned pole. Every total, list and workbook row is read from here.
CREATE VIEW ledger AS
WITH joined AS (
  SELECT p.pole_id, p.circuit, p.lat, p.lon, p.result_date,
    coalesce(nullif(o.district, ''), nullif(p.district, ''), 'not given') AS district,
    coalesce(nullif(o.planner, ''), 'not given') AS planner,
    l.planned_year, l.cost, l.reason, l.sent_for_check,
    c.decision, c.measured, c.low, c.high, c.at_least, c.source,
    o.order_id, o.order_type, o.state, o.changed_date, o.due_date, o.new_date,
    CASE WHEN o.state = 'moved' THEN greatest(0, date_diff('day', o.due_date, o.new_date) / 365.25) END AS years_moved
  FROM plan l JOIN poles p USING (pole_id) JOIN checks c USING (pole_id)
  LEFT JOIN matches m ON m.pole_id = p.pole_id LEFT JOIN orders o USING (order_id)
), proof AS (
  SELECT *, decision = 'keep' AND measured AS proven,
    coalesce(order_type = 'replace', false) AS is_replacement
  FROM joined
), used AS (
  SELECT *, proven AND is_replacement AND state IN ('cancelled', 'moved')
      AND coalesce(changed_date >= result_date, false) AS used
  FROM proof
)
SELECT u.*,
  used AND coalesce(changed_date <= s.closed_through, false) AS booked,
  proven AND is_replacement AND state = 'open' AS still_open,
  proven AND is_replacement AND state = 'done' AND coalesce(changed_date >= result_date, false) AS spent_anyway,
  proven AND is_replacement AND state <> 'open' AND coalesce(changed_date < result_date, true) AS before_result,
  proven AND order_id IS NULL AS no_order,
  decision = 'keep' AND NOT measured AS on_paper,
  decision = 'replace' AND coalesce(order_type = 'reinforce' AND state = 'done', false) AS reinforced,
  deferral(cost, s.deferral_years, s.discount_rate, s.cost_growth) AS value_planned,
  CASE WHEN proven THEN deferral(cost, s.deferral_years, s.discount_rate, s.cost_growth) ELSE 0 END AS value_proven,
  CASE WHEN used THEN deferral(cost, least(s.deferral_years, coalesce(years_moved, s.deferral_years)),
    s.discount_rate, s.cost_growth) ELSE 0 END AS value_used,
  CASE WHEN booked THEN value_used ELSE 0 END AS value_booked
FROM used u CROSS JOIN settings s;
