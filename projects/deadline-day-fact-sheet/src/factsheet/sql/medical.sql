SELECT m.note, m.fact, m.value, m.entered, m.file, m.received,
       m.entered > (SELECT max(released_at) FROM claim_release WHERE player = :player) AS newer
FROM claim_medical AS m WHERE m.player = :player
ORDER BY m.entered, m.claim_id;
