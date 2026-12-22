DROP TABLE IF EXISTS events, shipper_updates, calls, loads, checkpoint_writes, checkpoint_blobs, checkpoints,
    checkpoint_migrations CASCADE;

CREATE TABLE loads (
    id text PRIMARY KEY,
    carrier text NOT NULL,
    dispatcher text NOT NULL,
    origin text NOT NULL,
    destination text NOT NULL,
    cargo text NOT NULL,
    appointment timestamp NOT NULL,
    last_city text NOT NULL,
    last_seen timestamp NOT NULL,
    eta timestamp,
    status text NOT NULL DEFAULT 'No recent update'
);

CREATE TABLE calls (
    id serial PRIMARY KEY,
    load_id text NOT NULL REFERENCES loads ON DELETE CASCADE,
    shipper_down boolean NOT NULL DEFAULT false
);

CREATE TABLE events (
    id serial PRIMARY KEY,
    call_id int NOT NULL REFERENCES calls ON DELETE CASCADE,
    step text NOT NULL,
    ok boolean NOT NULL,
    detail text NOT NULL,
    ms int NOT NULL DEFAULT 0
);

-- One row per call: a retried send cannot deliver the same update twice.
CREATE TABLE shipper_updates (
    call_id int PRIMARY KEY REFERENCES calls ON DELETE CASCADE,
    load_id text NOT NULL,
    city text NOT NULL,
    eta timestamp NOT NULL
);
