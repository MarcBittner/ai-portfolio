-- From pg_stat_statements, or from the code of the release.

-- intel-api: list indicators that still count
SELECT id, value, expires_at FROM indicators WHERE kind = $1 AND expires_at > now();

-- intel-api: show the score of an indicator
SELECT id, value, source_score FROM indicators WHERE id = $1;

-- intel-api: list feeds
SELECT id, name, last_read_at FROM feeds ORDER BY name;

-- feed-worker: store an indicator
INSERT INTO indicators (feed_id, kind, value, expires_at, source_score)
VALUES (1, 'domain', $1, now() + interval '30 days', $2);

-- feed-worker: extend an indicator seen again
UPDATE indicators SET expires_at = now() + interval '45 days' WHERE id = 2;

-- feed-worker: mark a feed as read
UPDATE feeds SET last_read_at = now() WHERE id = 1;

-- nightly-export: export indicators that still count
SELECT kind, value, expires_at FROM indicators WHERE expires_at > now() ORDER BY id;
