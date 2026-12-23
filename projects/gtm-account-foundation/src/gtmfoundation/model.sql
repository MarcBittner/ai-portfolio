CREATE OR REPLACE MACRO clean_site(s) AS regexp_replace(lower(coalesce(s, '')), '^www\.', '');
CREATE OR REPLACE MACRO clean_name(s) AS
    regexp_replace(regexp_replace(lower(s), ',? (inc|llc|ltd)\.?$', ''), '[^a-z0-9]', '', 'g');

-- A vendor row joins an account on website, or on exact cleaned name when it sends no website.
-- Anything else waits for a person.
CREATE OR REPLACE VIEW vendor_match AS
WITH vendor AS (
    SELECT record_id, company, website, 'intent' AS source FROM intent_signals
    UNION ALL SELECT record_id, company, website, 'firmographic' FROM firmographics
)
SELECT v.record_id, v.source, v.company, clean_site(v.website) AS website,
    coalesce(d.crm_id, s.crm_id, n.crm_id) AS crm_id,
    CASE WHEN d.record_id IS NOT NULL THEN 'steward'
         WHEN s.crm_id IS NOT NULL THEN 'website'
         WHEN n.crm_id IS NOT NULL THEN 'name'
         ELSE 'unmatched' END AS matched_by
FROM vendor v
LEFT JOIN steward_decisions d ON d.record_id = v.record_id
LEFT JOIN crm_accounts s ON clean_site(v.website) <> '' AND clean_site(s.website) = clean_site(v.website)
LEFT JOIN crm_accounts n ON clean_site(v.website) = '' AND clean_name(n.name) = clean_name(v.company);

CREATE OR REPLACE VIEW product_signals AS
WITH by_account AS (
    SELECT website,
        avg(active_agents) FILTER (week > DATE '2030-03-15' - 28) AS recent,
        avg(active_agents) FILTER (week <= DATE '2030-03-15' - 28) AS prior
    FROM product_usage GROUP BY website
)
SELECT c.crm_id, round(b.recent / s.seats, 2) AS adoption, round(b.recent / b.prior - 1, 2) AS usage_change,
    CASE WHEN b.recent < 0.5 * s.seats OR b.recent < 0.85 * b.prior THEN 'At risk'
         WHEN b.recent >= 0.75 * s.seats THEN 'Expansion ready'
         ELSE 'Healthy' END AS health
FROM crm_accounts c
JOIN by_account b ON b.website = c.website
JOIN subscriptions s USING (crm_id);

CREATE OR REPLACE VIEW account_360 AS
SELECT c.crm_id, c.name AS account, c.region, c.segment, c.partner, c.stage,
    coalesce(f.industry, 'Unknown') AS industry, i.intent_score, c.open_pipeline,
    coalesce(s.arr, 0) AS arr, s.seats, s.renewal_date, p.adoption, p.usage_change, p.health
FROM crm_accounts c
LEFT JOIN (SELECT m.crm_id, max(x.industry) AS industry FROM vendor_match m
           JOIN firmographics x USING (record_id) WHERE m.crm_id IS NOT NULL GROUP BY 1) f USING (crm_id)
LEFT JOIN (SELECT m.crm_id, max(x.intent_score) AS intent_score FROM vendor_match m
           JOIN intent_signals x USING (record_id) WHERE m.crm_id IS NOT NULL GROUP BY 1) i USING (crm_id)
LEFT JOIN subscriptions s USING (crm_id)
LEFT JOIN product_signals p USING (crm_id);
