CREATE TABLE IF NOT EXISTS events (
  event_id     text PRIMARY KEY,
  equipment_id text NOT NULL,
  recorded_at  timestamptz NOT NULL,
  payload      jsonb NOT NULL,
  lag_ms       integer NOT NULL,
  stored_at    timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS latest (
  equipment_id text PRIMARY KEY,
  recorded_at  timestamptz NOT NULL,
  lat          double precision NOT NULL,
  lon          double precision NOT NULL,
  engine_hours numeric(9,1) NOT NULL,
  firmware     text NOT NULL
);
CREATE TABLE IF NOT EXISTS dead_letters (
  id       serial PRIMARY KEY,
  body     text NOT NULL,
  reason   text NOT NULL,
  poison   boolean NOT NULL,
  attempts integer NOT NULL,
  dead_at  timestamptz NOT NULL DEFAULT now()
);
