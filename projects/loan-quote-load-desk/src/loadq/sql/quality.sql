-- Bad rows are set aside with the rule they broke; the rest of the batch still loads.
INSERT INTO quarantine
SELECT 'application events', e.event_id, 'funded_before_applied', e.app_id || ' funded ' || e.event_at || ' before it was submitted'
FROM stg_events e JOIN (
  SELECT app_id, min(applied_at) AS applied_at FROM (
    SELECT app_id, event_at AS applied_at FROM stg_events WHERE status = 'submitted'
    UNION ALL SELECT app_id, applied_at FROM fact_application)
  GROUP BY app_id) a USING (app_id)
WHERE e.status = 'funded' AND e.event_at < a.applied_at;

INSERT INTO quarantine
SELECT 'lender offers', offer_id, 'apr_out_of_range', lender || ' sent APR ' || apr || ' (allowed 0 to 36)'
FROM stg_offers WHERE apr IS NULL OR apr <= 0 OR apr > 36;

DELETE FROM stg_events WHERE event_id IN (SELECT record_id FROM quarantine);
DELETE FROM stg_offers WHERE offer_id IN (SELECT record_id FROM quarantine);
