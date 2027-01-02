-- RUNSTATUS: 4 hold, 5 queued, 7 processing, 9 success.
-- A job that still waits must be held on one side and set to run on the other,
-- and any server it names must exist on the new side.
SELECT n.PRCSINSTANCE AS INSTANCE,
       n.PRCSNAME AS JOB,
       n.RUNDTTM AS RUNS_AT,
       o.RUNSTATUS AS OLD_STATUS,
       n.RUNSTATUS AS NEW_STATUS,
       n.SERVERNAMERQST AS SERVER,
       CASE
         WHEN n.RUNSTATUS IN ('5', '7') AND o.RUNSTATUS IN ('5', '7', '9') THEN 'runs_twice'
         WHEN n.RUNSTATUS = '4' AND o.RUNSTATUS = '4' THEN 'runs_never'
         WHEN o.RUNSTATUS <> '9' AND TRIM(n.SERVERNAMERQST) <> ''
              AND NOT EXISTS (SELECT 1 FROM CUT_NEW_SERVER s WHERE s.PRCS_SERVER = n.SERVERNAMERQST) THEN 'server_gone'
         ELSE ''
       END AS PROBLEM,
       CASE WHEN o.RUNSTATUS = '9' THEN 'ended' ELSE 'waiting' END AS STATE
FROM PSPRCSRQST n
JOIN OLDSYS.PSPRCSRQST o ON o.PRCSINSTANCE = n.PRCSINSTANCE
WHERE n.RUNSTATUS <> '9' OR o.RUNSTATUS <> '9'
ORDER BY n.RUNDTTM, n.PRCSINSTANCE
