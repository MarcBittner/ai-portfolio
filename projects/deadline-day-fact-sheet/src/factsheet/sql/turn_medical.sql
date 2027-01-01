INSERT INTO claim_medical
SELECT json_extract(l.value, '$.id'), json_extract(l.value, '$.player'), json_extract(l.value, '$.note'),
       json_extract(l.value, '$.fact'), json_extract(l.value, '$.value'),
       json_extract(l.value, '$.entered'), r.name || '.json', r.received
FROM raw_medical AS r, json_each(r.content, '$.lines') AS l;
