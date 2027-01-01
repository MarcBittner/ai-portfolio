-- Which claim is believed. The rules in order; the first that applies to a claim names its verdict.
-- Never a majority, never the newest date alone: if no claim of the owner stands alone, nothing is used.
WITH RECURSIVE
c AS (SELECT * FROM claim_shared WHERE player = :player AND fact = :fact),
origin(claim_id, root) AS (
  SELECT claim_id, claim_id FROM c WHERE copy_of IS NULL
  UNION
  SELECT c.claim_id, origin.root FROM c JOIN origin ON c.copy_of = origin.claim_id
),
replaced AS (SELECT replaces AS claim_id FROM c WHERE replaces IS NOT NULL),
judged AS (
  SELECT c.*, CASE
      WHEN c.question <> :asks THEN 'other_question'
      WHEN c.claim_id IN (SELECT claim_id FROM replaced) THEN 'replaced'
      WHEN origin.root IN (SELECT claim_id FROM replaced) THEN 'copy_of_replaced'
      WHEN c.copy_of IS NOT NULL THEN 'copy'
      WHEN c.source <> :owner THEN 'not_owner'
      WHEN c.as_of < :oldest THEN 'too_old'
      ELSE 'counts'
    END AS verdict
  FROM c LEFT JOIN origin ON origin.claim_id = c.claim_id
),
answers AS (SELECT count(*) AS n FROM (SELECT DISTINCT value, out_of FROM judged WHERE verdict = 'counts'))
SELECT claim_id, question, value, out_of, unit, source, copy_of, replaces, entered, as_of, file, received, verdict,
       verdict = 'counts' AND (SELECT n FROM answers) = 1
         AND claim_id = (SELECT min(claim_id) FROM judged WHERE verdict = 'counts') AS used
FROM judged
ORDER BY as_of, claim_id;
