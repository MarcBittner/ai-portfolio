DROP SCHEMA IF EXISTS provider CASCADE;
DROP TABLE IF EXISTS events, transfers;

CREATE TABLE transfers (
    id         serial PRIMARY KEY,
    household  text NOT NULL UNIQUE,
    phone      text NOT NULL UNIQUE,
    amount     integer NOT NULL CHECK (amount > 0),
    state      text NOT NULL DEFAULT 'ready' CHECK (state IN ('ready', 'sending', 'unknown', 'paid', 'declined')),
    revision   integer NOT NULL DEFAULT 1,
    reference  text NOT NULL UNIQUE,
    -- Declined requests. The provider may still pay one late, so they are never forgotten.
    old_references text[] NOT NULL DEFAULT '{}',
    attempts   integer NOT NULL DEFAULT 0,
    sent_at    timestamptz,
    field_note text
);

CREATE TABLE events (
    id          serial PRIMARY KEY,
    transfer_id integer NOT NULL REFERENCES transfers (id),
    at          timestamptz NOT NULL DEFAULT now(),
    text        text NOT NULL
);

-- Stands in for the mobile money company. Only provider.py reads or writes it.
CREATE SCHEMA provider;
CREATE TABLE provider.accounts (
    phone    text PRIMARY KEY,
    behaviour text NOT NULL DEFAULT 'answers'
);
CREATE TABLE provider.payments (
    id        serial PRIMARY KEY,
    reference text NOT NULL,
    phone     text NOT NULL,
    amount    integer NOT NULL,
    status    text NOT NULL
);
