INSERT INTO claim_shared
SELECT json_extract(l.value, '$.id'), json_extract(l.value, '$.player'), json_extract(l.value, '$.fact'),
       json_extract(l.value, '$.question'), json_extract(l.value, '$.value'), json_extract(l.value, '$.out_of'),
       json_extract(l.value, '$.unit'), json_extract(r.content, '$.source'), json_extract(l.value, '$.copy_of'),
       json_extract(l.value, '$.replaces'), json_extract(l.value, '$.entered'), json_extract(l.value, '$.as_of'),
       r.name || '.json', r.received
FROM raw_shared AS r, json_each(r.content, '$.lines') AS l;

INSERT INTO claim_release
SELECT json_extract(l.value, '$.id'), json_extract(l.value, '$.player'), json_extract(l.value, '$.word'),
       json_extract(l.value, '$.released_at'), r.name || '.json', r.received
FROM raw_release AS r, json_each(r.content, '$.lines') AS l;
