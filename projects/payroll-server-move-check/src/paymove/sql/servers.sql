-- Every role of the old list needs two places on the new side, in different fault domains;
-- the database as one primary and one standby.
SELECT o.ROLE AS ROLE,
       (SELECT COUNT(*) FROM CUT_NEW_SERVER n WHERE n.ROLE = o.ROLE) AS PLACES,
       (SELECT COUNT(DISTINCT n.FAULT_DOMAIN) FROM CUT_NEW_SERVER n WHERE n.ROLE = o.ROLE) AS FAULT_DOMAINS,
       (SELECT COUNT(DISTINCT n.DB_ROLE) FROM CUT_NEW_SERVER n
         WHERE n.ROLE = o.ROLE AND n.DB_ROLE IN ('PRIMARY', 'STANDBY')) AS DB_ROLES
FROM (SELECT DISTINCT ROLE FROM CUT_OLD_SERVER) o
ORDER BY o.ROLE
