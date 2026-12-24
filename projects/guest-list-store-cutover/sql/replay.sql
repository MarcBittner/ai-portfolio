-- The sync worker's write path, with each proposed fix behind one bit of the mask.
-- Temporary tables: what a visitor sends is never written to a permanent table.
CREATE TEMP TABLE IF NOT EXISTS replay_event (
  seq int PRIMARY KEY, id text, wedding text, party text, op text,
  update_time text COLLATE "C", before jsonb, after jsonb, direct boolean
) ON COMMIT DELETE ROWS;
CREATE TEMP TABLE IF NOT EXISTS replay_truth (
  wedding text, party text, doc jsonb, PRIMARY KEY (wedding, party)
) ON COMMIT DELETE ROWS;
CREATE TEMP TABLE IF NOT EXISTS replay_row (
  wedding text, party text, name text, rsvp text, seats int, meal text,
  update_time text COLLATE "C", deleted boolean NOT NULL DEFAULT false, PRIMARY KEY (wedding, party)
) ON COMMIT DELETE ROWS;
-- One line per applied change, added up at the end. The sum is the worker's running total,
-- without leaving thousands of dead versions of one row inside the transaction.
CREATE TEMP TABLE IF NOT EXISTS replay_total (wedding text, change int NOT NULL) ON COMMIT DELETE ROWS;
CREATE TEMP TABLE IF NOT EXISTS replay_seen (id text PRIMARY KEY) ON COMMIT DELETE ROWS;

CREATE OR REPLACE FUNCTION pg_temp.attending(doc jsonb) RETURNS int LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN doc->>'rsvp' = 'yes' THEN (doc->>'seats')::int ELSE 0 END
$$;

CREATE OR REPLACE FUNCTION pg_temp.replay(mask int)
RETURNS TABLE (wedding text, headcount int, differences jsonb) LANGUAGE plpgsql AS $$
#variable_conflict use_column
DECLARE
  ev replay_event;
  known text COLLATE "C";
BEGIN
  TRUNCATE replay_row, replay_seen, replay_total;

  FOR ev IN SELECT * FROM replay_event e WHERE NOT e.direct OR mask & 16 > 0 ORDER BY e.seq LOOP
    -- [ledger]
    IF mask & 4 > 0 THEN
      INSERT INTO replay_seen VALUES (ev.id) ON CONFLICT DO NOTHING;
      CONTINUE WHEN NOT FOUND;
    END IF;
    -- [compare]
    IF mask & 1 > 0 THEN
      SELECT r.update_time INTO known FROM replay_row r WHERE r.wedding = ev.wedding AND r.party = ev.party;
      CONTINUE WHEN known >= ev.update_time;
    END IF;
    -- [end]
    IF ev.op = 'delete' THEN
      -- [marker]
      IF mask & 2 > 0 THEN
        INSERT INTO replay_row VALUES (ev.wedding, ev.party, '', 'pending', 0, '', ev.update_time, true)
        ON CONFLICT (wedding, party) DO UPDATE SET deleted = true, update_time = excluded.update_time;
      ELSE
        DELETE FROM replay_row r WHERE r.wedding = ev.wedding AND r.party = ev.party;
      END IF;
      -- [end]
    ELSE
      INSERT INTO replay_row VALUES (ev.wedding, ev.party, ev.after->>'name', ev.after->>'rsvp',
        (ev.after->>'seats')::int, ev.after->>'meal', ev.update_time, false)
      ON CONFLICT (wedding, party) DO UPDATE SET name = excluded.name, rsvp = excluded.rsvp,
        seats = excluded.seats, meal = excluded.meal, update_time = excluded.update_time, deleted = false;
    END IF;
    INSERT INTO replay_total
    VALUES (ev.wedding, coalesce(pg_temp.attending(ev.after), 0) - coalesce(pg_temp.attending(ev.before), 0));
  END LOOP;

  -- [count]
  IF mask & 8 > 0 THEN
    TRUNCATE replay_total;
    INSERT INTO replay_total SELECT r.wedding, r.seats FROM replay_row r WHERE r.rsvp = 'yes' AND NOT r.deleted;
  END IF;
  -- [end]

  RETURN QUERY
  SELECT w.wedding, coalesce(t.attending, 0)::int, coalesce(d.list, '[]')
    FROM (SELECT DISTINCT e.wedding FROM replay_event e) w
    LEFT JOIN (SELECT wedding, sum(change) AS attending FROM replay_total GROUP BY 1) t ON t.wedding = w.wedding
    LEFT JOIN (
      SELECT coalesce(f.wedding, p.wedding) AS wedding,
             jsonb_agg(jsonb_build_object('party', coalesce(f.party, p.party), 'firebase', f.doc, 'postgres', p.doc)
                       ORDER BY coalesce(f.party, p.party)) AS list
        FROM replay_truth f
        FULL JOIN (
          SELECT r.wedding, r.party,
                 jsonb_build_object('name', r.name, 'rsvp', r.rsvp, 'seats', r.seats, 'meal', r.meal) AS doc
            FROM replay_row r WHERE NOT r.deleted
        ) p ON p.wedding = f.wedding AND p.party = f.party
       WHERE f.doc IS DISTINCT FROM p.doc
       GROUP BY 1
    ) d ON d.wedding = w.wedding;
END $$;
