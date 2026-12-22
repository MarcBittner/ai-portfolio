DROP TABLE IF EXISTS client, staff, service, staff_service, resource, appointment, payment, event, ledger,
  advance, message, automation, sent CASCADE;
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE client (id serial PRIMARY KEY, name text NOT NULL, pet text NOT NULL, zip text NOT NULL,
  waitlist boolean NOT NULL DEFAULT false);
CREATE TABLE staff (id serial PRIMARY KEY, name text NOT NULL);
CREATE TABLE resource (id serial PRIMARY KEY, name text NOT NULL, kind text NOT NULL);
CREATE TABLE service (id serial PRIMARY KEY, name text NOT NULL, minutes int NOT NULL, cents int NOT NULL,
  needs text NOT NULL);
CREATE TABLE staff_service (staff_id int REFERENCES staff, service_id int REFERENCES service,
  PRIMARY KEY (staff_id, service_id));

-- The database, not the application, is what makes a double booking impossible.
CREATE TABLE appointment (id serial PRIMARY KEY, client_id int NOT NULL REFERENCES client,
  service_id int NOT NULL REFERENCES service, staff_id int NOT NULL REFERENCES staff,
  resource_id int NOT NULL REFERENCES resource, starts timestamp NOT NULL, ends timestamp NOT NULL,
  cents int NOT NULL, status text NOT NULL DEFAULT 'booked', series int,
  EXCLUDE USING gist (staff_id WITH =, tsrange(starts, ends) WITH &&) WHERE (status <> 'cancelled'),
  EXCLUDE USING gist (resource_id WITH =, tsrange(starts, ends) WITH &&) WHERE (status <> 'cancelled'));

CREATE TABLE payment (id serial PRIMARY KEY, appointment_id int REFERENCES appointment,
  client_id int NOT NULL REFERENCES client, cents int NOT NULL, tip int NOT NULL DEFAULT 0, card text NOT NULL,
  status text NOT NULL, risk int NOT NULL DEFAULT 0, reasons text[] NOT NULL DEFAULT '{}',
  disputed boolean NOT NULL DEFAULT false, created timestamp NOT NULL DEFAULT localtimestamp);
CREATE UNIQUE INDEX one_charge_per_appointment ON payment (appointment_id)
  WHERE status IN ('processing', 'paid', 'held');

CREATE TABLE event (id text PRIMARY KEY, payment_id int NOT NULL REFERENCES payment, body text NOT NULL,
  deliveries int NOT NULL DEFAULT 1);
CREATE TABLE ledger (id serial PRIMARY KEY, payment_id int NOT NULL REFERENCES payment, account text NOT NULL,
  cents int NOT NULL);
CREATE TABLE advance (id int PRIMARY KEY DEFAULT 1 CHECK (id = 1), cents int NOT NULL, fee int NOT NULL,
  holdback_pct int NOT NULL);
CREATE TABLE message (id serial PRIMARY KEY, client_id int NOT NULL REFERENCES client, sender text NOT NULL,
  body text NOT NULL, created timestamp NOT NULL DEFAULT localtimestamp);
CREATE TABLE automation (key text PRIMARY KEY, enabled boolean NOT NULL);
CREATE TABLE sent (key text PRIMARY KEY);
