DROP TABLE IF EXISTS access_log, results, patients, ranges;

CREATE TABLE patients (id serial PRIMARY KEY, mrn text UNIQUE NOT NULL, name text NOT NULL, dob date NOT NULL);

CREATE TABLE ranges (
  marker text PRIMARY KEY, unit text NOT NULL,
  lab_low float NOT NULL, lab_high float NOT NULL,
  clinic_low float NOT NULL, clinic_high float NOT NULL,
  critical_low float, critical_high float
);

CREATE TABLE results (
  id serial PRIMARY KEY,
  message_id text UNIQUE NOT NULL,
  lab text NOT NULL, panel text NOT NULL,
  mrn text NOT NULL, dob date NOT NULL,
  patient_id int REFERENCES patients(id),
  markers jsonb NOT NULL,
  arrived_at timestamptz NOT NULL,
  signed_at timestamptz, signed_by text,
  told_at timestamptz, told_by text, message text
);

CREATE TABLE access_log (
  id serial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(),
  who text NOT NULL, result_id int REFERENCES results(id), action text NOT NULL
);
