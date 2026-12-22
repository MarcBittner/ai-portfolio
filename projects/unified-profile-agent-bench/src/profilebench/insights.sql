-- Calculated insight: one row per unified individual.
SELECT l.profile_id,
       COALESCE((SELECT SUM(o.total) FROM sales_order o JOIN profile_link x ON x.record_id = o.record_id
                 WHERE x.profile_id = l.profile_id), 0) AS lifetime_value,
       (SELECT MIN(o.days_ago) FROM sales_order o JOIN profile_link x ON x.record_id = o.record_id
         WHERE x.profile_id = l.profile_id) AS days_since_order,
       (SELECT COUNT(*) FROM service_case c JOIN profile_link x ON x.record_id = c.record_id
         WHERE x.profile_id = l.profile_id AND c.is_open = 1) AS open_cases
  FROM profile_link l
 GROUP BY l.profile_id
