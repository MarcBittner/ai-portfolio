INSERT INTO claim_limit
SELECT json_extract(l.value, '$.id'), json_extract(l.value, '$.player'), json_extract(l.value, '$.minutes'),
       json_extract(l.value, '$.released_at'), r.name || '.json', r.received
FROM raw_limit AS r, json_each(r.content, '$.lines') AS l;
