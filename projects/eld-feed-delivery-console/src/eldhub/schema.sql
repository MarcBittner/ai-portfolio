DROP TABLE IF EXISTS deliveries, readings, events, subscribers, adapters;

CREATE TABLE adapters (
    provider text PRIMARY KEY,
    spec jsonb NOT NULL,
    published boolean NOT NULL DEFAULT false,
    version int NOT NULL DEFAULT 0
);

-- The raw payload is stored before anything reads it, so a mapping bug can be fixed and replayed.
CREATE TABLE events (
    id bigserial PRIMARY KEY,
    provider text NOT NULL,
    event_key text NOT NULL,
    payload jsonb NOT NULL,
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'normalized', 'held')),
    reason text,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (provider, event_key)
);
CREATE INDEX events_queue ON events (id) WHERE status = 'queued';

CREATE TABLE readings (
    event_id bigint PRIMARY KEY REFERENCES events (id),
    provider text NOT NULL,
    carrier text NOT NULL,
    vehicle text NOT NULL,
    recorded_at timestamptz NOT NULL,
    lat double precision NOT NULL,
    lon double precision NOT NULL,
    speed_mph double precision NOT NULL,
    odometer_miles double precision NOT NULL,
    duty_status text NOT NULL
);
CREATE INDEX readings_vehicle ON readings (carrier, vehicle, recorded_at DESC);

CREATE TABLE subscribers (
    name text PRIMARY KEY,
    kind text NOT NULL,
    secret text NOT NULL,
    mode text NOT NULL DEFAULT 'healthy' CHECK (mode IN ('healthy', 'failing')),
    consented text[] NOT NULL
);

CREATE TABLE deliveries (
    id bigserial PRIMARY KEY,
    subscriber text NOT NULL REFERENCES subscribers (name),
    event_id bigint NOT NULL REFERENCES events (id),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'delivered', 'dead')),
    attempts int NOT NULL DEFAULT 0,
    next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    delivered_at timestamptz,
    last_error text,
    UNIQUE (subscriber, event_id)
);
CREATE INDEX deliveries_due ON deliveries (next_attempt_at) WHERE status = 'pending';
