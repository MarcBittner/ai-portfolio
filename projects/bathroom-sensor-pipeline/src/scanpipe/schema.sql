DROP SCHEMA IF EXISTS scanpipe CASCADE;
DROP SCHEMA IF EXISTS warehouse CASCADE;
CREATE SCHEMA scanpipe;
CREATE SCHEMA warehouse;
SET search_path = scanpipe;

CREATE TABLE system (id int PRIMARY KEY, minute int NOT NULL, wifi_down boolean NOT NULL, ehr_broken boolean NOT NULL,
  duplicates int NOT NULL, rejected int NOT NULL, release_note text NOT NULL);
CREATE TABLE device (id text PRIMARY KEY, community text NOT NULL, room int NOT NULL, firmware text NOT NULL,
  last_seen int NOT NULL, next_seq int NOT NULL, last_bowel_minute int NOT NULL);
-- What a device still holds because the cloud has not acknowledged it.
CREATE TABLE device_buffer (device_id text REFERENCES device, seq int, captured int NOT NULL,
  features jsonb NOT NULL, PRIMARY KEY (device_id, seq));
CREATE TABLE ingest (device_id text, seq int, received int NOT NULL, sha256 text NOT NULL, image_key text NOT NULL,
  PRIMARY KEY (device_id, seq));
CREATE TABLE image (key text PRIMARY KEY, body bytea NOT NULL);
CREATE TABLE queue (id serial PRIMARY KEY, body jsonb NOT NULL, attempts int NOT NULL DEFAULT 0);
CREATE TABLE scan (id text PRIMARY KEY, device_id text NOT NULL, captured int NOT NULL, received int NOT NULL,
  features jsonb NOT NULL, image_key text NOT NULL);
CREATE TABLE care_alert (id serial PRIMARY KEY, device_id text NOT NULL, signal text NOT NULL, evidence text NOT NULL,
  scan_id text, raised int NOT NULL, captured int NOT NULL, acked boolean NOT NULL DEFAULT false);
CREATE TABLE ehr_outbox (alert_id int PRIMARY KEY REFERENCES care_alert, key text UNIQUE NOT NULL,
  status text NOT NULL, attempts int NOT NULL, next_minute int NOT NULL, resource jsonb NOT NULL, last_error text);
-- Stands in for the customer's care-record system.
CREATE TABLE ehr_record (key text PRIMARY KEY, resource jsonb NOT NULL);
CREATE TABLE incident (id serial PRIMARY KEY, key text NOT NULL, severity text NOT NULL, title text NOT NULL,
  runbook text NOT NULL, opened int NOT NULL, resolved int, acked boolean NOT NULL DEFAULT false);
CREATE TABLE log (id serial PRIMARY KEY, minute int NOT NULL, trace text, stage text NOT NULL, message text NOT NULL);

CREATE TABLE warehouse.scans (scan_id text PRIMARY KEY, community text NOT NULL, room int NOT NULL,
  captured_minute int NOT NULL, specific_gravity numeric(4,3), blood_index numeric(4,2), turbidity numeric(4,2),
  image_key text NOT NULL, firmware text NOT NULL);
