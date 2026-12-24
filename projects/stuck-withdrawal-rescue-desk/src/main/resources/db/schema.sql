DROP TABLE IF EXISTS ledger_entry, outbox, attempt, nonce_slot, withdrawal, wallet;

CREATE TABLE wallet (
    id            INT PRIMARY KEY CHECK (id = 1),
    run           TEXT   NOT NULL,
    address       TEXT   NOT NULL,
    token         TEXT   NOT NULL,
    next_nonce    BIGINT NOT NULL,
    base_fee      BIGINT NOT NULL,
    ceiling       BIGINT NOT NULL,
    confirmations INT    NOT NULL,
    version       BIGINT NOT NULL
);

CREATE TABLE withdrawal (
    id              TEXT PRIMARY KEY,
    idempotency_key TEXT        NOT NULL UNIQUE,
    payee           TEXT        NOT NULL,
    amount          BIGINT      NOT NULL CHECK (amount > 0),
    requested_at    TIMESTAMPTZ NOT NULL,
    trace_id        TEXT        NOT NULL
);

CREATE TABLE nonce_slot (
    nonce         BIGINT PRIMARY KEY,
    withdrawal_id TEXT NOT NULL REFERENCES withdrawal,
    phase         TEXT NOT NULL CHECK (phase IN ('OPEN', 'CONFIRMING', 'PAID', 'CANCELLED', 'REVERTED', 'FOREIGN'))
);

-- The last line of defence: a withdrawal cannot hold a second nonce while the first can still pay, or has paid.
CREATE UNIQUE INDEX one_nonce_that_can_pay ON nonce_slot (withdrawal_id) WHERE phase IN ('OPEN', 'CONFIRMING', 'PAID');

CREATE TABLE attempt (
    id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nonce     BIGINT NOT NULL REFERENCES nonce_slot,
    kind      TEXT   NOT NULL CHECK (kind IN ('PAY', 'CANCEL')),
    hash      TEXT   NOT NULL UNIQUE,
    raw       TEXT   NOT NULL,
    max_fee   BIGINT NOT NULL,
    tip       BIGINT NOT NULL,
    delivery  TEXT   NOT NULL DEFAULT 'NOT_SENT' CHECK (delivery IN ('NOT_SENT', 'ACCEPTED', 'REFUSED', 'NO_ANSWER')),
    answer    TEXT,
    seen      TEXT   NOT NULL DEFAULT 'MISSING' CHECK (seen IN ('MISSING', 'POOL', 'INCLUDED', 'REVERTED')),
    block     BIGINT
);

CREATE TABLE outbox (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run           TEXT        NOT NULL,
    withdrawal_id TEXT        NOT NULL REFERENCES withdrawal,
    type          TEXT        NOT NULL,
    detail        TEXT        NOT NULL,
    amount        BIGINT      NOT NULL,
    at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    published     BOOLEAN     NOT NULL DEFAULT false
);

CREATE TABLE ledger_entry (
    event_id      TEXT PRIMARY KEY,
    withdrawal_id TEXT   NOT NULL UNIQUE,
    amount        BIGINT NOT NULL
);
