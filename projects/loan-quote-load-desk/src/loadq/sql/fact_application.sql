-- Replayed records are dropped by id, so running a batch twice changes nothing.
CREATE OR REPLACE TEMP TABLE new_events AS
SELECT DISTINCT ON (event_id) * FROM stg_events WHERE event_id NOT IN (SELECT event_id FROM seen_event);
CREATE OR REPLACE TEMP TABLE new_offers AS
SELECT DISTINCT ON (offer_id) * FROM stg_offers WHERE offer_id NOT IN (SELECT offer_id FROM seen_offer);

INSERT INTO fact_application (app_id, borrower_id, applied_at, requested, offers)
SELECT app_id, any_value(borrower_id), min(event_at), max(amount), 0
FROM new_events WHERE status = 'submitted' AND app_id NOT IN (SELECT app_id FROM fact_application)
GROUP BY app_id;

UPDATE fact_application SET funded_at = e.event_at, funded = e.amount
FROM new_events e WHERE e.app_id = fact_application.app_id AND e.status = 'funded';

UPDATE fact_application SET offers = offers + o.n, offered_at = coalesce(offered_at, o.first_at),
  best_apr = least(coalesce(best_apr, o.apr), o.apr)
FROM (SELECT app_id, count(*) AS n, min(apr) AS apr, min(offered_at) AS first_at FROM new_offers GROUP BY app_id) o
WHERE o.app_id = fact_application.app_id;

-- Each application points at the borrower as they were on the day they applied.
UPDATE fact_application SET borrower_key = d.borrower_key
FROM dim_borrower d
WHERE fact_application.borrower_key IS NULL AND d.borrower_id = fact_application.borrower_id
  AND fact_application.applied_at >= d.valid_from
  AND fact_application.applied_at < coalesce(d.valid_to, TIMESTAMP '9999-01-01');

INSERT INTO seen_event SELECT event_id FROM new_events;
INSERT INTO seen_offer SELECT offer_id FROM new_offers;
