DROP VIEW IF EXISTS claim_status;
DROP TABLE IF EXISTS extracts, runs, signoffs, mappings, exceptions, claims, raw_rows, files;

CREATE TABLE files (
  id serial PRIMARY KEY, feed text NOT NULL, name text NOT NULL,
  status text NOT NULL CHECK (status IN ('landed', 'loaded', 'rejected')),
  problem text, declared_rows int NOT NULL, declared_paid numeric(12,2) NOT NULL
);
-- Landing zone: rows exactly as sent, so a fix can be replayed without asking the sender again.
CREATE TABLE raw_rows (file_id int REFERENCES files, line int, data jsonb NOT NULL, PRIMARY KEY (file_id, line));
CREATE TABLE claims (
  file_id int, line int, client text NOT NULL, claim_id text NOT NULL, txn text NOT NULL,
  member_token text NOT NULL, ndc text NOT NULL, fill_date date NOT NULL, generic boolean NOT NULL,
  plan_paid numeric(10,2) NOT NULL, note text NOT NULL, phi_masked int NOT NULL,
  PRIMARY KEY (file_id, line)
);
CREATE TABLE exceptions (file_id int, line int, client text NOT NULL, claim_id text NOT NULL,
  reason text NOT NULL, plan_paid numeric(10,2) NOT NULL, PRIMARY KEY (file_id, line));
CREATE TABLE mappings (feed text, source_column text, target text NOT NULL, PRIMARY KEY (feed, source_column));
CREATE TABLE signoffs (client text PRIMARY KEY, rows int NOT NULL, reason text NOT NULL);
CREATE TABLE runs (id serial PRIMARY KEY, file_name text, stage text NOT NULL, rows_in int NOT NULL,
  rows_out int NOT NULL, ms numeric(8,1) NOT NULL);
CREATE TABLE extracts (id serial PRIMARY KEY, client text NOT NULL, rows int NOT NULL,
  plan_paid numeric(12,2) NOT NULL, sha256 text NOT NULL, body text NOT NULL);

-- One definition of "counts", shared by the dashboard, the lineage view and the extract.
CREATE VIEW claim_status AS
SELECT c.*,
  CASE
    WHEN row_number() OVER (PARTITION BY c.claim_id, c.txn ORDER BY c.file_id, c.line) > 1 THEN 'duplicate'
    WHEN c.txn = 'B2' THEN 'reversal'
    WHEN EXISTS (SELECT 1 FROM claims r WHERE r.claim_id = c.claim_id AND r.txn = 'B2') THEN 'reversed'
    ELSE 'counted'
  END AS status
FROM claims c;
