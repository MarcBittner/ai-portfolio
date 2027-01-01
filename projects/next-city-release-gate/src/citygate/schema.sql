CREATE EXTENSION IF NOT EXISTS vector;

DROP TABLE IF EXISTS chunks, district_map, visits;

CREATE TABLE chunks (
    id bigserial PRIMARY KEY,
    space text NOT NULL,
    version int NOT NULL,
    city text NOT NULL,
    section text NOT NULL,
    title text NOT NULL,
    body text NOT NULL,
    amended text,
    superseded boolean NOT NULL,
    embedding vector(256) NOT NULL,
    tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', body)) STORED
);
CREATE INDEX chunks_place ON chunks (space, city, version);

CREATE TABLE district_map (
    city text NOT NULL,
    district text NOT NULL,
    area polygon NOT NULL
);

CREATE TABLE visits (
    space text PRIMARY KEY,
    data jsonb NOT NULL,
    touched timestamptz NOT NULL DEFAULT now()
);

-- A transaction that has set no city sees no row at all.
ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunks FORCE ROW LEVEL SECURITY;
CREATE POLICY one_city ON chunks
    USING (space = current_setting('app.space', true) AND city = current_setting('app.city', true))
    WITH CHECK (space = current_setting('app.space', true) AND city = current_setting('app.city', true));

ALTER TABLE district_map ENABLE ROW LEVEL SECURITY;
ALTER TABLE district_map FORCE ROW LEVEL SECURITY;
CREATE POLICY one_city ON district_map USING (city = current_setting('app.city', true));
