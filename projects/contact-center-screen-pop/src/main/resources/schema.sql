DROP TABLE IF EXISTS call_history, platform_events, calls, agents, customers CASCADE;

CREATE TABLE agents (
  extension text PRIMARY KEY,
  name      text NOT NULL,
  platform  text NOT NULL CHECK (platform IN ('genesys', 'cisco'))
);

CREATE TABLE customers (
  id        int PRIMARY KEY,
  phone     text NOT NULL UNIQUE,
  name      text NOT NULL,
  plan      text NOT NULL,
  open_case text
);

CREATE TABLE calls (
  platform  text NOT NULL,
  call_ref  text NOT NULL,
  extension text NOT NULL REFERENCES agents,
  phone     text NOT NULL,
  state     text NOT NULL CHECK (state IN ('ringing', 'talking', 'held', 'ended')),
  event_ms  bigint NOT NULL,
  first_ms  bigint NOT NULL,
  received  bigint NOT NULL,
  PRIMARY KEY (platform, call_ref)
);
CREATE INDEX calls_open_by_agent ON calls (extension, received DESC) WHERE state <> 'ended';
DROP SEQUENCE IF EXISTS message_order;
CREATE SEQUENCE message_order;

CREATE TABLE platform_events (
  id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  platform  text NOT NULL,
  event_id  text NOT NULL,
  call_ref  text NOT NULL,
  state     text NOT NULL,
  event_ms  bigint NOT NULL,
  outcome   text NOT NULL,
  body      text NOT NULL
);
CREATE INDEX platform_events_id ON platform_events (platform, event_id);

CREATE TABLE call_history (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  queue        text NOT NULL,
  extension    text NOT NULL,
  started_at   timestamptz NOT NULL,
  talk_seconds int NOT NULL,
  outcome      text NOT NULL
);

-- p_ordered = false is the faulty integration the demo compares against: every message overwrites.
CREATE OR REPLACE FUNCTION apply_call_event(
  p_platform text, p_event_id text, p_call_ref text, p_extension text, p_phone text,
  p_state text, p_event_ms bigint, p_body text, p_ordered boolean) RETURNS text
LANGUAGE plpgsql AS $$
DECLARE
  result text := 'applied';
  changed int;
BEGIN
  IF p_ordered THEN
    PERFORM pg_advisory_xact_lock(hashtextextended(p_platform || ':' || p_event_id, 0));
    IF EXISTS (SELECT 1 FROM platform_events WHERE platform = p_platform AND event_id = p_event_id) THEN
      result := 'duplicate';
    END IF;
  END IF;
  IF result = 'applied' THEN
    INSERT INTO calls AS c (platform, call_ref, extension, phone, state, event_ms, first_ms, received)
    VALUES (p_platform, p_call_ref, p_extension, p_phone, p_state, p_event_ms, p_event_ms, nextval('message_order'))
    ON CONFLICT (platform, call_ref) DO UPDATE
      SET state = excluded.state, extension = excluded.extension, event_ms = excluded.event_ms,
          first_ms = least(c.first_ms, excluded.first_ms), received = excluded.received
      WHERE NOT p_ordered OR (c.state <> 'ended' AND excluded.event_ms > c.event_ms);
    GET DIAGNOSTICS changed = ROW_COUNT;
    IF changed = 0 THEN
      result := 'late';
    END IF;
  END IF;
  INSERT INTO platform_events (platform, event_id, call_ref, state, event_ms, outcome, body)
  VALUES (p_platform, p_event_id, p_call_ref, p_state, p_event_ms, result, p_body);
  RETURN result;
END $$;

CREATE OR REPLACE FUNCTION record_ended_call() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'UPDATE' THEN
    IF OLD.state = 'ended' THEN
      RETURN NEW;
    END IF;
  END IF;
  INSERT INTO call_history (queue, extension, started_at, talk_seconds, outcome)
  VALUES ('billing', NEW.extension, to_timestamp(NEW.first_ms / 1000.0),
          greatest(0, (NEW.event_ms - NEW.first_ms) / 1000), 'answered');
  RETURN NEW;
END $$;

CREATE TRIGGER calls_ended AFTER INSERT OR UPDATE ON calls
  FOR EACH ROW WHEN (NEW.state = 'ended')
  EXECUTE FUNCTION record_ended_call();

INSERT INTO agents VALUES
  ('1001', 'Ana',  'genesys'), ('1002', 'Ben',  'genesys'), ('1003', 'Chi',  'genesys'), ('1004', 'Dev',  'genesys'),
  ('2001', 'Eli',  'cisco'),   ('2002', 'Fay',  'cisco'),   ('2003', 'Gus',  'cisco'),   ('2004', 'Hana', 'cisco');

INSERT INTO customers
SELECT n,
       '+1555' || lpad(n::text, 7, '0'),
       (ARRAY['Avery','Blake','Casey','Devon','Emery','Finley','Harper','Jordan','Morgan','Riley'])[1 + n % 10] || ' ' ||
       (ARRAY['Abbott','Barnes','Cole','Diaz','Ellis','Flores','Grant','Hayes','Iyer','Jones','Kim'])[1 + n % 11],
       (ARRAY['Home internet','Mobile family','Business voice','TV bundle'])[1 + n % 4],
       CASE WHEN n % 3 = 0 THEN (ARRAY['Disputed late fee','No dial tone since Monday','Router replacement in transit'])[1 + n % 7 % 3] END
FROM generate_series(1, 50000) n;

INSERT INTO call_history (queue, extension, started_at, talk_seconds, outcome)
SELECT (ARRAY['billing','support','sales','retention','dispatch','claims','returns','priority'])[1 + n % 8],
       (ARRAY['1001','1002','1003','1004','2001','2002','2003','2004'])[1 + (n / 7) % 8],
       now() - (n * interval '10 seconds'),
       30 + (n * 37) % 600,
       CASE WHEN n % 11 = 0 THEN 'abandoned' WHEN n % 17 = 0 THEN 'transferred' ELSE 'answered' END
FROM generate_series(1, 250000) n;

ANALYZE;
