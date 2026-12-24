-- Remove what we hold for these records, then insert the file.
DELETE FROM events USING incoming
WHERE events.feed = incoming.feed AND events.record_id = incoming.record_id;

INSERT INTO events
SELECT * FROM incoming WHERE NOT is_deleted
QUALIFY row_number() OVER (PARTITION BY feed, record_id ORDER BY src_row DESC) = 1;
