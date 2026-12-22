CREATE TABLE IF NOT EXISTS agents (
  id         int PRIMARY KEY,
  name       text NOT NULL,
  skill      text NOT NULL,
  busy       boolean NOT NULL DEFAULT false,
  idle_since timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE IF NOT EXISTS calls (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  sip_call_id   text NOT NULL UNIQUE,
  scenario      text NOT NULL,
  skill         text NOT NULL,
  caller        text NOT NULL,
  symmetric_rtp boolean NOT NULL,
  agent_id      int REFERENCES agents (id),
  state         text NOT NULL DEFAULT 'ringing' CHECK (state IN ('ringing', 'connected', 'completed', 'rejected')),
  offered_media text,
  finding       text,
  started_at    timestamptz NOT NULL DEFAULT clock_timestamp(),
  ended_at      timestamptz
);
CREATE INDEX IF NOT EXISTS calls_skill_recent ON calls (skill, started_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_call_per_agent ON calls (agent_id) WHERE ended_at IS NULL;

CREATE TABLE IF NOT EXISTS sip_messages (
  id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  call_id   bigint NOT NULL REFERENCES calls (id) ON DELETE CASCADE,
  from_side text NOT NULL,
  at_ms     int NOT NULL,
  raw       text NOT NULL
);
CREATE INDEX IF NOT EXISTS sip_messages_call ON sip_messages (call_id, id);

CREATE TABLE IF NOT EXISTS rtp_streams (
  call_id   bigint NOT NULL REFERENCES calls (id) ON DELETE CASCADE,
  direction text NOT NULL,
  sent      int NOT NULL,
  received  int NOT NULL,
  loss_pct  numeric(5, 1) NOT NULL,
  jitter_ms numeric(7, 1) NOT NULL,
  mos       numeric(3, 2) NOT NULL,
  PRIMARY KEY (call_id, direction)
);

-- SKIP LOCKED lets simultaneous calls take different agents. busy is a column of the locked row on purpose:
-- READ COMMITTED re-checks it after locking, which a subquery on calls would not.
CREATE OR REPLACE FUNCTION route_call(p_call bigint) RETURNS int LANGUAGE plpgsql AS $$
DECLARE
  chosen int;
BEGIN
  SELECT a.id INTO chosen
    FROM agents a
    JOIN calls c ON c.id = p_call AND c.skill = a.skill
   WHERE NOT a.busy
   ORDER BY a.idle_since, a.id
     FOR UPDATE OF a SKIP LOCKED
   LIMIT 1;
  IF chosen IS NULL THEN
    UPDATE calls SET state = 'rejected', ended_at = clock_timestamp() WHERE id = p_call;
  ELSE
    UPDATE agents SET busy = true WHERE id = chosen;
    UPDATE calls SET state = 'connected', agent_id = chosen WHERE id = p_call;
  END IF;
  RETURN chosen;
END $$;

CREATE OR REPLACE FUNCTION mark_agent_idle() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  UPDATE agents SET busy = false, idle_since = clock_timestamp() WHERE id = NEW.agent_id;
  RETURN NEW;
END $$;

CREATE OR REPLACE TRIGGER agent_free_after_call AFTER UPDATE OF ended_at ON calls
  FOR EACH ROW WHEN (OLD.ended_at IS NULL AND NEW.ended_at IS NOT NULL AND NEW.agent_id IS NOT NULL)
  EXECUTE FUNCTION mark_agent_idle();

INSERT INTO agents (id, name, skill) VALUES
  (1, 'Ana', 'billing'), (2, 'Ben', 'billing'), (3, 'Chi', 'billing'),
  (4, 'Dev', 'support'), (5, 'Eve', 'support'), (6, 'Fay', 'support')
ON CONFLICT (id) DO NOTHING;
