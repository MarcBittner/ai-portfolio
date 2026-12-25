-- Which message speaks for each station, buy line, station day and detection,
-- seen from delivery number :upto.
WITH seen AS (
  SELECT m.id, m.kind, m.key, m.revision, m.station, m.body, MAX(d.seq) AS last_seq
  FROM delivery d JOIN message m ON m.id = d.message
  WHERE d.workspace = :workspace AND d.seq <= :upto
  GROUP BY m.id
),
ranked AS (
  SELECT *,
         COUNT(*) OVER (PARTITION BY kind, key, revision) AS files,
         MAX(revision) OVER (PARTITION BY kind, key) AS newest
  FROM seen
),
agreed AS (
  -- Two different files that carry one revision number contradict each other: neither may speak.
  SELECT *, ROW_NUMBER() OVER (PARTITION BY kind, key ORDER BY revision DESC) AS place
  FROM ranked WHERE files = 1
),
arrival AS (
  -- The common shortcut, kept for comparison: whatever came last overwrites the rest.
  SELECT *, ROW_NUMBER() OVER (PARTITION BY kind, key ORDER BY last_seq DESC) AS place
  FROM seen
)
SELECT 'speaks' AS role, kind, key, revision, station, body FROM agreed WHERE place = 1 AND :rule = 'revision'
UNION ALL
SELECT 'speaks', kind, key, revision, station, body FROM arrival WHERE place = 1 AND :rule = 'arrival'
UNION ALL
SELECT 'conflict', kind, key, revision, station, MIN(body) FROM ranked
WHERE files > 1 AND revision = newest AND :rule = 'revision'
GROUP BY kind, key, revision
ORDER BY 1, 2, 3, 4;
