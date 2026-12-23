DROP SCHEMA IF EXISTS desk CASCADE;
CREATE SCHEMA desk;
SET search_path TO desk;

CREATE TABLE stages (position int PRIMARY KEY, name text NOT NULL, owner_role text NOT NULL,
  sla_days int NOT NULL, exit_item text, trigger_note text NOT NULL);
CREATE TABLE adjusters (id serial PRIMARY KEY, name text NOT NULL, pod text NOT NULL, tier int NOT NULL);
CREATE TABLE claims (id serial PRIMARY KEY, ref text NOT NULL UNIQUE, insured text NOT NULL, peril text NOT NULL,
  adjuster_id int NOT NULL REFERENCES adjusters, stage int NOT NULL REFERENCES stages,
  signed date NOT NULL, stage_since date NOT NULL, submitted date,
  claimed numeric NOT NULL DEFAULT 0, collected numeric NOT NULL DEFAULT 0);
CREATE TABLE file_items (claim_id int REFERENCES claims, item text, added date NOT NULL, PRIMARY KEY (claim_id, item));
CREATE TABLE activity (id serial PRIMARY KEY, claim_id int NOT NULL REFERENCES claims,
  kind text NOT NULL CHECK (kind IN ('client call', 'client email', 'carrier email', 'stage')),
  at date NOT NULL, note text NOT NULL);
CREATE TABLE findings (id serial PRIMARY KEY, claim_id int NOT NULL REFERENCES claims, check_key text NOT NULL,
  outcome text NOT NULL CHECK (outcome IN ('system fix', 'coaching item')), raised date NOT NULL,
  UNIQUE (claim_id, check_key));
CREATE TABLE standards (id text PRIMARY KEY, title text NOT NULL, body text NOT NULL);

-- Every score on screen, in the CSV and in the pre-read comes from this view.
CREATE VIEW file_checks AS
SELECT c.id AS claim_id, k.position, k.check_key, k.label, k.passed, k.evidence
FROM claims c
CROSS JOIN LATERAL (
  SELECT max(at) FILTER (WHERE kind LIKE 'client %') AS client_at,
         max(at) FILTER (WHERE kind = 'carrier email') AS carrier_at
  FROM activity a WHERE a.claim_id = c.id) l
CROSS JOIN LATERAL (VALUES
  (1, 'policy', 'Policy on file', true,
     EXISTS (SELECT 1 FROM file_items f WHERE f.claim_id = c.id AND f.item = 'Policy'), 'Policy document'),
  (2, 'photos', 'Loss photos on file', current_date - c.signed >= 7,
     EXISTS (SELECT 1 FROM file_items f WHERE f.claim_id = c.id AND f.item = 'Loss photos'), 'Required by day 7'),
  (3, 'contact', 'Client contact logged in the last 14 days', c.stage < 7,
     COALESCE(current_date - l.client_at <= 14, false),
     COALESCE('Last logged ' || (current_date - l.client_at) || ' days ago', 'No call or email logged')),
  (4, 'submitted30', 'Submitted to carrier within 30 days of signing',
     c.submitted IS NOT NULL OR current_date - c.signed > 30,
     COALESCE(c.submitted - c.signed <= 30, false),
     COALESCE('Sent on day ' || (c.submitted - c.signed), 'Not sent, day ' || (current_date - c.signed))),
  (5, 'proof', 'Proof of loss on file', c.submitted IS NOT NULL,
     EXISTS (SELECT 1 FROM file_items f WHERE f.claim_id = c.id AND f.item = 'Proof of loss'), 'Required once submitted'),
  (6, 'carrier', 'Carrier follow-up logged in the last 14 days',
     c.stage IN (5, 6) AND current_date - c.submitted >= 7,
     COALESCE(current_date - l.carrier_at <= 14, false),
     COALESCE('Last logged ' || (current_date - l.carrier_at) || ' days ago', 'No carrier email logged'))
) AS k(position, check_key, label, applies, passed, evidence)
WHERE k.applies;

CREATE VIEW file_status AS
SELECT c.id, c.ref, c.insured, c.peril, a.name AS adjuster, a.pod, a.tier, c.stage, s.name AS stage_name,
  current_date - c.signed AS age_days, current_date - c.stage_since AS stage_days, s.sla_days,
  c.stage < 7 AND current_date - c.stage_since > s.sla_days AS overdue,
  c.submitted - c.signed AS days_to_submit, c.claimed, c.collected,
  k.passed, k.total
FROM claims c
JOIN adjusters a ON a.id = c.adjuster_id
JOIN stages s ON s.position = c.stage
JOIN LATERAL (SELECT count(*) FILTER (WHERE passed)::int AS passed, count(*)::int AS total
              FROM file_checks WHERE claim_id = c.id) k ON true;

CREATE VIEW scorecards AS
SELECT CASE WHEN GROUPING(pod) = 1 THEN 'Department' WHEN GROUPING(adjuster) = 1 THEN 'Pod' ELSE 'Adjuster' END AS level,
  COALESCE(adjuster, pod, 'All claims') AS name, pod, max(tier) AS tier,
  count(*) FILTER (WHERE stage < 7)::int AS open_files,
  count(*) FILTER (WHERE overdue)::int AS past_timer,
  round(100.0 * sum(passed) FILTER (WHERE age_days >= 45) / NULLIF(sum(total) FILTER (WHERE age_days >= 45), 0))::int
    AS audit_45_pct,
  round(100.0 * count(*) FILTER (WHERE days_to_submit <= 30)
    / NULLIF(count(*) FILTER (WHERE days_to_submit IS NOT NULL OR age_days > 30), 0))::int AS submitted_30_pct,
  round(avg(days_to_submit))::int AS avg_days_to_submit,
  sum(claimed)::float AS claimed, sum(collected)::float AS collected,
  round(100.0 * sum(collected) / NULLIF(sum(claimed), 0))::int AS collected_pct
FROM file_status
GROUP BY ROLLUP (pod, adjuster);
