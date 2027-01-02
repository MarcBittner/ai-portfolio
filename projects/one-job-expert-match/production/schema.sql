-- One row and one vector for each job. Nodes and links as in the SQLite graph. Made-up data only.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE nodes (id text PRIMARY KEY, type text NOT NULL, name text NOT NULL);
CREATE TABLE links (src text NOT NULL, dst text NOT NULL, rel text NOT NULL);
CREATE INDEX links_src ON links (src, rel);
CREATE INDEX links_dst ON links (dst, rel);
CREATE TABLE facts (job text NOT NULL, n integer NOT NULL, kind text NOT NULL, PRIMARY KEY (job, n));
CREATE TABLE jobs (job text PRIMARY KEY, person text NOT NULL, body text NOT NULL, embedding vector(64) NOT NULL);
-- No approximate index: pgvector then compares every row (exact search), so no right job is left out.
