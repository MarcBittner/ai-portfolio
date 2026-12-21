-- PostgreSQL shape of what the in-memory pipeline does. Not executed by the demo.
CREATE TABLE return_events (
    source      text        NOT NULL,
    event_id    text        NOT NULL,
    return_id   text        NOT NULL,
    type        text        NOT NULL CHECK (type IN ('return_initiated','drop_off_scanned','carrier_pickup','warehouse_received','refund_issued')),
    occurred_at timestamptz NOT NULL,
    location    text,
    payload_md5 text        NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source, event_id)
);
CREATE INDEX return_events_return ON return_events (return_id, type, occurred_at);

CREATE TABLE returns (
    return_id   text PRIMARY KEY,
    location    text,
    initiated   timestamptz,
    dropped_off timestamptz,
    picked_up   timestamptz,
    received    timestamptz,
    refunded    timestamptz
);

CREATE TABLE dead_letters (
    id          bigserial PRIMARY KEY,
    source      text, event_id text,
    outcome     text NOT NULL CHECK (outcome IN ('rejected','conflict')),
    reason      text NOT NULL,
    body        jsonb NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now()
);
