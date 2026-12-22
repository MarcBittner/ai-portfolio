DROP TABLE IF EXISTS displaced, booking, requirement, request, task_log, step, engineer;

CREATE TABLE engineer (
  id serial PRIMARY KEY,
  name text NOT NULL,
  region text NOT NULL,
  weekly_hours int NOT NULL CHECK (weekly_hours > 0),
  skills text[] NOT NULL
);
CREATE TABLE request (
  id serial PRIMARY KEY,
  carrier text NOT NULL,
  title text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('presales', 'implementation', 'expansion')),
  note text NOT NULL,
  target_week int NOT NULL,
  committed boolean NOT NULL DEFAULT false
);
CREATE TABLE booking (
  id serial PRIMARY KEY,
  engineer_id int NOT NULL REFERENCES engineer,
  week int NOT NULL,
  hours int NOT NULL CHECK (hours >= 0),
  kind text NOT NULL CHECK (kind IN ('presales', 'implementation', 'expansion', 'product')),
  label text NOT NULL,
  request_id int REFERENCES request
);
CREATE TABLE displaced (
  request_id int NOT NULL REFERENCES request,
  booking_id int NOT NULL REFERENCES booking,
  hours int NOT NULL CHECK (hours > 0)
);
CREATE TABLE requirement (
  id serial PRIMARY KEY,
  request_id int NOT NULL REFERENCES request,
  code text NOT NULL,
  source text NOT NULL,
  answer text,
  UNIQUE (request_id, code)
);
CREATE TABLE step (
  code text PRIMARY KEY,
  name text NOT NULL,
  automation text NOT NULL,
  saving_pct int NOT NULL CHECK (saving_pct BETWEEN 0 AND 100),
  automated boolean NOT NULL DEFAULT false
);
CREATE TABLE task_log (
  step text NOT NULL REFERENCES step,
  week int NOT NULL,
  carrier text NOT NULL,
  hours numeric(6, 1) NOT NULL,
  wait_days numeric(4, 1) NOT NULL
);
