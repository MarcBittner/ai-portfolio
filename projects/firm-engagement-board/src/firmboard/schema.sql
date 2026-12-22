DROP TABLE IF EXISTS time_entries, document_requests, tasks, engagements, clients, staff;

CREATE TABLE staff (id serial PRIMARY KEY, name text NOT NULL, hourly_rate numeric(8,2) NOT NULL, weekly_hours int NOT NULL);
CREATE TABLE clients (id serial PRIMARY KEY, name text NOT NULL, contact text NOT NULL);
CREATE TABLE engagements (
  id serial PRIMARY KEY,
  client_id int NOT NULL REFERENCES clients(id),
  owner_id int NOT NULL REFERENCES staff(id),
  service text NOT NULL,
  due date NOT NULL
);
CREATE TABLE tasks (
  id serial PRIMARY KEY,
  engagement_id int NOT NULL REFERENCES engagements(id),
  position int NOT NULL,
  title text NOT NULL,
  estimate_hours numeric(5,2) NOT NULL,
  needs_documents boolean NOT NULL DEFAULT false,
  done boolean NOT NULL DEFAULT false
);
CREATE TABLE document_requests (
  id serial PRIMARY KEY,
  engagement_id int NOT NULL REFERENCES engagements(id),
  name text NOT NULL,
  requested date NOT NULL,
  received date
);
CREATE TABLE time_entries (
  id serial PRIMARY KEY,
  engagement_id int NOT NULL REFERENCES engagements(id),
  staff_id int NOT NULL REFERENCES staff(id),
  hours numeric(5,2) NOT NULL CHECK (hours > 0 AND hours <= 24),
  note text NOT NULL DEFAULT '',
  billed boolean NOT NULL DEFAULT false
);
CREATE INDEX ON tasks (engagement_id);
CREATE INDEX ON document_requests (engagement_id);
CREATE INDEX ON time_entries (engagement_id);
