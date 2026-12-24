SELECT 'Salesforce' AS source, sf_id AS source_id, first_name, last_name, email,
       sha256(email) AS email_sha256, phone, NULL AS crm_id, loyalty_tier, NULL::BOOLEAN AS email_opt_in, 0 AS hits
FROM {{ ref('stg_salesforce_contacts') }}
UNION ALL
SELECT 'HubSpot', hs_id, first_name, last_name, email, sha256(email), phone, sf_contact_id, NULL, email_opt_in, 0
FROM {{ ref('stg_hubspot_contacts') }}
UNION ALL
SELECT 'Adobe', visitor_id, NULL, NULL, NULL, max(login_email_sha256), NULL, NULL, NULL, NULL, count(*)::INTEGER
FROM {{ ref('stg_adobe_hits') }}
GROUP BY visitor_id
