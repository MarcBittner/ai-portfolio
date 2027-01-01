-- intel-api: list indicators that still count
SELECT id, value, valid_until, handling FROM indicators WHERE kind = $1 AND valid_until > now();

-- intel-api: list feeds
SELECT id, name, last_read_at FROM feeds ORDER BY name;

-- feed-worker: store an indicator
INSERT INTO indicators (feed_id, kind, value, valid_until, handling)
VALUES (1, 'domain', $1, now() + interval '30 days', 'restricted');

-- feed-worker: extend an indicator seen again
UPDATE indicators SET valid_until = now() + interval '60 days' WHERE id = 1;

-- feed-worker: mark a feed as read
UPDATE feeds SET last_read_at = now() WHERE id = 1;

-- triage-assistant: read an indicator
SELECT kind, value, valid_until, handling FROM indicators WHERE id = $1;

-- triage-assistant: save a note
INSERT INTO triage_notes (indicator_id, note) VALUES (1, $1);
