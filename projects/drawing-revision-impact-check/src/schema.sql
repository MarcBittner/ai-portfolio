DROP TABLE IF EXISTS measurements, parts, drawings, runs;
CREATE TABLE drawings (rev text PRIMARY KEY, dxf text NOT NULL);
CREATE TABLE parts (serial text PRIMARY KEY, stage text NOT NULL CHECK (stage IN ('machining','in stock','tubes rolled')));
CREATE TABLE measurements (
  serial text NOT NULL REFERENCES parts,
  feature text NOT NULL,
  value_mm double precision NOT NULL,
  PRIMARY KEY (serial, feature)
);
CREATE TABLE runs (id serial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), body jsonb NOT NULL);
