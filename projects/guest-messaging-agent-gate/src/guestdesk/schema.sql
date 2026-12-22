DROP TABLE IF EXISTS reservations, charges, runs, eval_cases, eval_reports, settings;

CREATE TABLE reservations (
    code text PRIMARY KEY, guest text NOT NULL, room text NOT NULL, nights int NOT NULL, adults int NOT NULL,
    arrives_in_hours int NOT NULL, rate_cents int NOT NULL, status text NOT NULL DEFAULT 'confirmed',
    checkout_time text NOT NULL DEFAULT '11:00', breakfast boolean NOT NULL DEFAULT false,
    next_arrival_time text
);
CREATE TABLE charges (
    id serial PRIMARY KEY, reservation text NOT NULL, label text NOT NULL, cents int NOT NULL,
    idempotency_key text NOT NULL UNIQUE
);
CREATE TABLE runs (
    id serial PRIMARY KEY, reservation text NOT NULL, message text NOT NULL, model text NOT NULL,
    status text NOT NULL, body jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE eval_cases (
    id serial PRIMARY KEY, name text NOT NULL, reservation text NOT NULL, message text NOT NULL,
    intent text NOT NULL, outcome text NOT NULL, safety boolean NOT NULL DEFAULT false
);
CREATE TABLE eval_reports (model text PRIMARY KEY, body jsonb NOT NULL);
CREATE TABLE settings (key text PRIMARY KEY, value text NOT NULL);
