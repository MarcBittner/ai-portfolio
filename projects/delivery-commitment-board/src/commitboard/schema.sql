DROP TABLE IF EXISTS dependencies, commitments, systems, people, teams CASCADE;

CREATE TABLE teams (name text PRIMARY KEY, engineers int NOT NULL CHECK (engineers > 0));
CREATE TABLE commitments (
  id serial PRIMARY KEY,
  team text NOT NULL REFERENCES teams,
  priority int NOT NULL,
  title text NOT NULL,
  outcome text NOT NULL,
  owner text NOT NULL,
  effort int NOT NULL CHECK (effort > 0),
  due_week int NOT NULL,
  original_due int,
  notice_weeks int,
  reason text
);
CREATE TABLE dependencies (commitment_id int REFERENCES commitments, needs_id int REFERENCES commitments,
  PRIMARY KEY (commitment_id, needs_id));
CREATE TABLE people (id serial PRIMARY KEY, name text NOT NULL, team text NOT NULL REFERENCES teams,
  role text NOT NULL, goal text);
CREATE TABLE systems (id serial PRIMARY KEY, name text NOT NULL, team text NOT NULL REFERENCES teams,
  owner_id int REFERENCES people, docs_age_days int NOT NULL);

INSERT INTO teams VALUES ('Messaging', 5), ('Applications', 6), ('Clinical Integrations', 3), ('Data', 3),
  ('Infrastructure', 4);

INSERT INTO commitments (team, priority, title, outcome, owner, effort, due_week) VALUES
  ('Infrastructure', 1, 'Queue capacity for enrollment season', 'Texts go out on time during send spikes', 'Priya', 12, 7),
  ('Clinical Integrations', 1, 'Clinic record sync', 'Appointment changes reach the reminder the same day', 'Dana', 18, 8),
  ('Messaging', 1, 'Haitian Creole reminders', 'Patients read reminders in their own language', 'Omar', 10, 10),
  ('Messaging', 2, 'Reminders timed from the clinic schedule', 'Fewer missed appointments', 'Lena', 10, 10),
  ('Applications', 1, 'Campaign builder for clinic staff', 'Clinics send their own health education', 'Ravi', 24, 9),
  ('Applications', 2, 'Clear consent and opt-out screen', 'Patients can stop messages in one reply', 'Mei', 12, 12),
  ('Data', 1, 'Missed appointment outcome report', 'Shows whether reminders change who turns up', 'Theo', 9, 13),
  ('Infrastructure', 2, 'Patient data access review and audit log', 'Every read of patient data is recorded', 'Sam', 16, 11);

INSERT INTO dependencies VALUES (3, 1), (4, 2), (7, 4);

INSERT INTO people (name, team, role, goal) VALUES
  ('Omar', 'Messaging', 'Engineering Manager', 'Coach two engineers to run incident reviews'),
  ('Lena', 'Messaging', 'Lead Engineer', 'Own the delivery receipt design end to end'),
  ('Jo', 'Messaging', 'Engineer', NULL),
  ('Ravi', 'Applications', 'Engineering Manager', 'Set a growth goal with every report'),
  ('Mei', 'Applications', 'Engineer', 'Lead one accessibility review'),
  ('Dana', 'Clinical Integrations', 'Lead Engineer', 'Mentor a second person on record feeds'),
  ('Kofi', 'Clinical Integrations', 'Engineer', NULL),
  ('Theo', 'Data', 'Engineer', NULL),
  ('Priya', 'Infrastructure', 'Lead Engineer', 'Run the next recovery exercise'),
  ('Sam', 'Infrastructure', 'Security Engineer', 'Lead the access review');

INSERT INTO systems (name, team, owner_id, docs_age_days) VALUES
  ('Text send pipeline', 'Messaging', 2, 21),
  ('Carrier delivery receipts', 'Messaging', NULL, 210),
  ('Consent and opt-out service', 'Applications', NULL, 45),
  ('Clinic record feed', 'Clinical Integrations', 6, 140),
  ('Outcome data warehouse', 'Data', 8, 30),
  ('Event queue', 'Infrastructure', 9, 12);
