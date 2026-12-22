CREATE TABLE IF NOT EXISTS note (
    id        serial PRIMARY KEY,
    said_on   date   NOT NULL,
    source    text   NOT NULL,
    body      text   NOT NULL,
    body_hash text   NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS entity (
    id   serial PRIMARY KEY,
    name text   NOT NULL,
    kind text   NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS entity_name ON entity (lower(name));
CREATE TABLE IF NOT EXISTS alias (
    alias     text NOT NULL,
    entity_id int  NOT NULL REFERENCES entity,
    note_id   int  NOT NULL REFERENCES note,
    PRIMARY KEY (alias, entity_id, note_id)
);
-- Append-only: a change is a new row, and end dates are derived at read time.
CREATE TABLE IF NOT EXISTS assertion (
    id           serial  PRIMARY KEY,
    subject_id   int     NOT NULL REFERENCES entity,
    relation     text    NOT NULL,
    object_id    int     REFERENCES entity,
    value        text,
    valid_from   date    NOT NULL,
    ends         boolean NOT NULL DEFAULT false,
    note_id      int     NOT NULL REFERENCES note,
    extracted_by text    NOT NULL,
    CHECK ((object_id IS NULL) <> (value IS NULL))
);
CREATE INDEX IF NOT EXISTS assertion_lookup ON assertion (subject_id, relation, valid_from);
