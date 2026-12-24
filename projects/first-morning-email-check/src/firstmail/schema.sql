-- The exports as they came, one table each, plus the answers. Everything below them is a view,
-- so a changed answer changes the emails and the totals without touching a row.
CREATE TABLE users (user_id TEXT PRIMARY KEY, name TEXT, email TEXT, active INT, market TEXT);
CREATE TABLE mailboxes (address TEXT PRIMARY KEY, name TEXT, aliases TEXT);
CREATE TABLE accounts (account_id TEXT PRIMARY KEY, name TEXT, website TEXT, market TEXT, owner_id TEXT, site TEXT);
CREATE TABLE contacts (contact_id TEXT, account_id TEXT, name TEXT, email TEXT);
CREATE TABLE deals (deal_id TEXT PRIMARY KEY, account_id TEXT, name TEXT, amount TEXT, stage TEXT, close_date TEXT,
                    created_date TEXT, owner_id TEXT, next_step TEXT,
                    amount_point REAL, amount_comma REAL, close_mdy TEXT, close_dmy TEXT);  -- both readings, made once
CREATE TABLE messages (mailbox TEXT, contact_email TEXT, date TEXT);
CREATE TABLE report (owner_id TEXT PRIMARY KEY, open_deals INT, open_amount REAL);
CREATE INDEX contact_account ON contacts (account_id);
CREATE INDEX message_contact ON messages (contact_email);

CREATE TABLE contacted (account_id TEXT PRIMARY KEY, day TEXT);  -- last message to each account, made once

CREATE TABLE date_style (market TEXT PRIMARY KEY, style TEXT);
CREATE TABLE amount_style (market TEXT PRIMARY KEY, style TEXT);
CREATE TABLE stage_meaning (stage TEXT PRIMARY KEY, meaning TEXT);
CREATE TABLE successor (user_id TEXT, account_id TEXT, seller_id TEXT, PRIMARY KEY (user_id, account_id));
CREATE TABLE same_account (account_id TEXT PRIMARY KEY, main_id TEXT);
CREATE TABLE today (day TEXT);

CREATE VIEW account AS
SELECT a.account_id, coalesce(s.main_id, a.account_id) AS main_id, a.name, a.market, a.owner_id
FROM accounts a LEFT JOIN same_account s USING (account_id);

CREATE VIEW deal AS
SELECT d.deal_id, d.name, d.owner_id, d.next_step, d.account_id,
       coalesce(m.name, a.name) AS account, a.main_id,
       coalesce(a.market, u.market) AS market,
       CASE ns.style WHEN 'comma' THEN d.amount_comma ELSE d.amount_point END AS amount, d.amount AS amount_text,
       CASE ds.style WHEN 'dmy' THEN d.close_dmy ELSE d.close_mdy END AS close_date, d.close_date AS close_text,
       coalesce(sm.meaning, 'open') AS meaning,
       CASE WHEN u.active THEN u.user_id ELSE x.seller_id END AS seller_id
FROM deals d
JOIN users u ON u.user_id = d.owner_id
LEFT JOIN account a ON a.account_id = d.account_id
LEFT JOIN accounts m ON m.account_id = a.main_id
LEFT JOIN date_style ds ON ds.market = coalesce(a.market, u.market)
LEFT JOIN amount_style ns ON ns.market = coalesce(a.market, u.market)
LEFT JOIN stage_meaning sm ON sm.stage = d.stage
LEFT JOIN successor x ON x.user_id = d.owner_id AND x.account_id = d.account_id;

CREATE VIEW last_contact AS
SELECT a.main_id, max(c.day) AS day
FROM account a JOIN contacted c USING (account_id)
GROUP BY a.main_id;

-- One row for each thing worth telling a seller about an open deal; the most pressing reason wins.
CREATE VIEW email_line AS
SELECT *, CASE reason WHEN 'closing' THEN 1 WHEN 'late' THEN 2 ELSE 3 END AS rank FROM (
SELECT d.seller_id, d.deal_id, d.name, d.account, d.amount, d.close_date, l.day AS last_contact, d.next_step,
       CASE WHEN d.close_date < t.day THEN 'late'
            WHEN d.close_date <= date(t.day, '+7 days') AND d.next_step = '' THEN 'closing'
            WHEN coalesce(l.day, '') < date(t.day, '-14 days') THEN 'quiet' END AS reason
FROM deal d CROSS JOIN today t LEFT JOIN last_contact l ON l.main_id = d.main_id
WHERE d.meaning = 'open' AND d.main_id IS NOT NULL AND d.seller_id IS NOT NULL);

-- Totals go by the owner in the CRM, because the customer's own report does.
CREATE VIEW owner_total AS
SELECT u.user_id AS owner_id, u.name, count(d.deal_id) AS deals, coalesce(sum(d.amount), 0) AS amount,
       group_concat(CASE WHEN d.deal_id IS NOT NULL AND d.amount IS NULL THEN d.deal_id END, ', ') AS unreadable
FROM users u LEFT JOIN deal d ON d.owner_id = u.user_id AND d.meaning = 'open'
GROUP BY u.user_id;
