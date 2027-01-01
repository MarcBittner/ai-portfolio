-- One row for every claim any of the three systems makes about a firm, ranked for one setting.
-- rank 1 is what is believed. $setting is 'salesforce', 'latest' or 'proven'; $firm is a firm id or '' for all.
--
-- entered: when the value got into the system. true_as_of: when somebody knew it to be so (empty if nobody says).
-- proof: 1 the person said or wrote it about themselves, 2 somebody else at the firm said it on a call,
--        3 a colleague typed it, 4 a dated list, 5 a list without a date or a copy from another system.
WITH family AS (
    SELECT Id AS firm_id, Id AS account_id FROM sf_account
    UNION ALL
    SELECT Id, ParentId FROM sf_account WHERE ParentId IS NOT NULL
),
changed AS (  -- the last time each Salesforce field was written, and by whom
    SELECT RecordId, Field, CreatedById, CreatedDate
    FROM sf_history
    QUALIFY row_number() OVER (PARTITION BY RecordId, Field ORDER BY CreatedDate DESC) = 1
),
sf_value AS (
    SELECT f.firm_id, 'contact' AS fact, o.ContactId AS value, '' AS about, o.Id AS record_id,
           'Opportunity.ContactId' AS field, o.CreatedDate AS made, o.LastModifiedById AS maker
    FROM family f JOIN sf_opportunity o ON o.AccountId = f.account_id
    UNION ALL
    SELECT f.firm_id, 'wait_until', o.Follow_Up_On__c, '', o.Id, 'Opportunity.Follow_Up_On__c', o.CreatedDate,
           o.LastModifiedById
    FROM family f JOIN sf_opportunity o ON o.AccountId = f.account_id WHERE o.Follow_Up_On__c IS NOT NULL
    UNION ALL
    SELECT f.firm_id, 'deal', CASE WHEN o.StageName = 'Closed Lost' THEN 'over' ELSE 'open' END, '', o.Id,
           'Opportunity.StageName', o.CreatedDate, o.LastModifiedById
    FROM family f JOIN sf_opportunity o ON o.AccountId = f.account_id
    UNION ALL
    SELECT a.Id, 'buys', CASE WHEN o.AccountId = a.ParentId THEN 'group' ELSE 'plant' END, '', o.Id,
           'Opportunity.AccountId', o.CreatedDate, o.LastModifiedById
    FROM sf_account a JOIN sf_opportunity o ON o.AccountId IN (a.Id, a.ParentId) WHERE a.ParentId IS NOT NULL
    UNION ALL
    SELECT c.AccountId, 'no_mail', CASE WHEN c.HasOptedOutOfEmail THEN 'yes' ELSE 'no' END, c.Id, c.Id,
           'Contact.HasOptedOutOfEmail', c.CreatedDate, NULL
    FROM sf_contact c
    UNION ALL
    SELECT c.AccountId, 'title', c.Title, c.Id, c.Id, 'Contact.Title', c.CreatedDate, NULL FROM sf_contact c
    UNION ALL
    -- A lead that was turned into a contact is left behind with old values, so only unturned ones count.
    SELECT c.AccountId, 'title', l.Title, c.Id, l.Id, 'Lead.Title', l.LastModifiedDate, NULL
    FROM sf_lead l JOIN sf_contact c ON c.Id = l.ConvertedContactId WHERE NOT l.IsConverted
    UNION ALL
    SELECT a.Id, 'employees', CAST(a.NumberOfEmployees AS VARCHAR), a.Id, a.Id, 'Account.NumberOfEmployees',
           a.CreatedDate, a.LastModifiedById
    FROM sf_account a
),
sf_claim AS (
    SELECT v.firm_id, v.fact, v.value, v.about, 'salesforce' AS system,
           CASE WHEN u.Type = 'Integration' THEN 'import' ELSE 'typed' END AS source,
           coalesce(u.Name, 'a colleague') AS who,
           coalesce(h.CreatedDate, v.made) AS entered,
           CASE WHEN u.Type = 'Integration' THEN NULL ELSE coalesce(h.CreatedDate, v.made) END AS true_as_of,
           CASE WHEN u.Type = 'Integration' THEN 5 ELSE 3 END AS proof,
           true AS current, true AS known_speaker, v.field, v.record_id, '' AS quote
    FROM sf_value v
    LEFT JOIN changed h ON h.RecordId = v.record_id AND h.Field = split_part(v.field, '.', 2)
    LEFT JOIN sf_user u ON u.Id = coalesce(h.CreatedById, v.maker)
),
hs_mapped AS (
    SELECT c.AccountId AS firm_id, c.Id AS contact_id, h.*,
           CASE h.property WHEN 'hs_buying_role' THEN 'contact' WHEN 'follow_up_on' THEN 'wait_until'
                           WHEN 'hs_email_optout' THEN 'no_mail' WHEN 'preferred_channel' THEN 'channel'
                           WHEN 'numemployees' THEN 'employees' WHEN 'jobtitle' THEN 'title' END AS fact
    FROM hs_history h JOIN sf_contact c ON c.Id = h.contact_id
),
hs_claim AS (
    SELECT firm_id, fact,
           CASE fact WHEN 'contact' THEN contact_id
                     WHEN 'no_mail' THEN CASE value WHEN 'true' THEN 'yes' ELSE 'no' END
                     WHEN 'channel' THEN CASE value WHEN 'Email' THEN 'mail' ELSE 'phone' END
                     ELSE value END AS value,
           CASE WHEN fact IN ('contact', 'wait_until') THEN '' WHEN fact = 'employees' THEN firm_id
                ELSE contact_id END AS about,
           'hubspot' AS system,
           CASE sourceType WHEN 'FORM' THEN 'form' WHEN 'IMPORT' THEN 'import' WHEN 'CRM_UI' THEN 'typed'
                           ELSE 'link' END AS source,
           CASE sourceType WHEN 'FORM' THEN 'a web form the person filled in' WHEN 'IMPORT' THEN 'an imported list'
                           WHEN 'CRM_UI' THEN 'a colleague' ELSE 'a link to another system' END AS who,
           ts AS entered,
           CASE sourceType WHEN 'FORM' THEN ts WHEN 'CRM_UI' THEN ts WHEN 'IMPORT' THEN list_date END AS true_as_of,
           CASE sourceType WHEN 'FORM' THEN 1 WHEN 'CRM_UI' THEN 3
                           WHEN 'IMPORT' THEN CASE WHEN list_date IS NULL THEN 5 ELSE 4 END ELSE 5 END AS proof,
           current, true AS known_speaker, property AS field, hs_id AS record_id, '' AS quote
    FROM hs_mapped WHERE fact IS NOT NULL
),
call_claims AS (
    SELECT firm_id, fact, value, about, 'call' AS system, 'call' AS source, speaker AS who, logged_at AS entered,
           said_at AS true_as_of, CASE WHEN own THEN 1 ELSE 2 END AS proof, true AS current,
           affiliation = 'External' AS known_speaker, 'transcript' AS field, call_id AS record_id, quote
    FROM call_claim
),
claims AS (
    SELECT *, CASE WHEN fact IN ('no_mail', 'title', 'employees') THEN about ELSE '' END AS person_key
    FROM (SELECT * FROM sf_claim UNION ALL SELECT * FROM hs_claim UNION ALL SELECT * FROM call_claims)
    WHERE $firm = '' OR firm_id = $firm
),
ranked AS (
    SELECT *, row_number() OVER (
        PARTITION BY firm_id, fact, person_key
        ORDER BY
            -- The two HubSpot rules see only what each system holds now; the third also sees what it held before.
            ($setting = 'proven' OR current) DESC,
            CASE WHEN $setting = 'salesforce' AND system = 'salesforce' THEN 0 ELSE 1 END,
            CASE WHEN $setting = 'proven' THEN proof END,
            CASE WHEN $setting = 'proven' THEN coalesce(true_as_of, '') END DESC,
            entered DESC, system, record_id, value
    ) AS rank
    FROM claims
),
-- A "no" to mail stands until the same person says yes again, under every setting.
no_mail AS (
    SELECT firm_id, about,
           max(coalesce(true_as_of, entered)) FILTER (WHERE value = 'yes') AS said_no,
           max(true_as_of) FILTER (WHERE value = 'no' AND proof = 1) AS said_yes_again
    FROM claims WHERE fact = 'no_mail' GROUP BY firm_id, about
)
SELECT r.*,
    -- Best proven only: a colleague typed something else after the proof. Somebody may know more.
    $setting = 'proven' AND r.rank = 1 AND r.proof < 3 AND EXISTS (
        SELECT 1 FROM claims c
        WHERE c.firm_id = r.firm_id AND c.fact = r.fact AND c.person_key = r.person_key AND c.proof = 3
          AND c.value <> r.value AND c.true_as_of > r.true_as_of) AS unsettled,
    n.said_no IS NOT NULL AND (n.said_yes_again IS NULL OR n.said_yes_again < n.said_no) AS mail_refused
FROM ranked r
LEFT JOIN no_mail n ON n.firm_id = r.firm_id AND n.about = r.about AND r.fact = 'no_mail'
ORDER BY r.firm_id, r.fact, r.person_key, r.rank
