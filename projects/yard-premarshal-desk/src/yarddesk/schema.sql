DROP TABLE IF EXISTS raw_yard, raw_appointments, containers, appointments, quarantine, decisions;

-- Landing tables keep the extract exactly as the terminal system sent it.
CREATE TABLE raw_yard (line int PRIMARY KEY, container_no text, position text);
CREATE TABLE raw_appointments (line serial PRIMARY KEY, container_no text, pickup_time text, trucker text);

CREATE TABLE containers (no text PRIMARY KEY, bay int, row_no int, tier int, loaded_bay int, loaded_row int,
                         loaded_tier int);
CREATE TABLE appointments (no text PRIMARY KEY, pickup_at timestamp, trucker text);
CREATE TABLE quarantine (id serial, source text, line int, raw text, reason text);
CREATE TABLE decisions (id serial PRIMARY KEY, container_no text, pickup_at timestamp, action text, reason text,
                        moves int);

CREATE OR REPLACE FUNCTION clean_no(text) RETURNS text LANGUAGE sql IMMUTABLE AS
$$ SELECT regexp_replace(upper($1), '[^A-Z0-9]', '', 'g') $$;

-- ISO 6346 check digit: a mistyped container number is caught before it reaches a plan.
CREATE OR REPLACE FUNCTION valid_no(c text) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN c !~ '^[A-Z]{4}[0-9]{7}$' THEN false ELSE (
    SELECT (sum(CASE WHEN ch ~ '[0-9]' THEN ch::int
               ELSE (ARRAY[10,12,13,14,15,16,17,18,19,20,21,23,24,25,26,27,28,29,30,31,32,34,35,36,37,38])[ascii(ch)-64]
               END * (1 << (i - 1))) % 11) % 10
    FROM generate_series(1, 10) AS i, LATERAL substr(c, i, 1) AS ch
  ) = right(c, 1)::int END
$$;
