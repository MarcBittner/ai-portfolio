-- One line per game of the last five, with the camera's distance if its file has arrived.
SELECT g.question AS game, g.as_of AS played, d.value, d.claim_id, d.file, d.received
FROM claim_shared AS g
LEFT JOIN claim_shared AS d
  ON d.player = g.player AND d.fact = 'distance' AND d.question = g.question AND d.source = :owner
WHERE g.player = :player AND g.fact = 'game'
ORDER BY g.as_of DESC
LIMIT :games;
