DROP TABLE IF EXISTS items, cycle, acceptances, release_state, release_log, deploys, months;
CREATE TABLE items (
    id serial PRIMARY KEY,
    position int NOT NULL,
    title text NOT NULL,
    area text NOT NULL,
    days int NOT NULL CHECK (days > 0),
    unknown text NOT NULL DEFAULT '',
    needs_team text NOT NULL DEFAULT '',
    agreed boolean NOT NULL DEFAULT false
);
CREATE TABLE cycle (
    engineers int NOT NULL,
    workdays int NOT NULL,
    oncall int NOT NULL,
    toil int NOT NULL,
    incidents int NOT NULL,
    leave int NOT NULL
);
CREATE TABLE acceptances (id serial PRIMARY KEY, signed_by text NOT NULL, fingerprint text NOT NULL);
CREATE TABLE release_state (version text NOT NULL, checked_version text, rollback text NOT NULL, oncall text NOT NULL);
CREATE TABLE release_log (id serial PRIMARY KEY, decision text NOT NULL, detail text NOT NULL);
CREATE TABLE deploys (
    id serial PRIMARY KEY,
    ai_assisted boolean NOT NULL,
    build_h numeric NOT NULL,
    wait_review_h numeric NOT NULL,
    review_h numeric NOT NULL,
    wait_release_h numeric NOT NULL,
    failed boolean NOT NULL,
    restore_min int
);
CREATE TABLE months (position int PRIMARY KEY, label text NOT NULL, planned int NOT NULL, delivered int NOT NULL);
