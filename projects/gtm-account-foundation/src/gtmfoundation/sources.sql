CREATE TABLE crm_accounts (crm_id VARCHAR, name VARCHAR, website VARCHAR, region VARCHAR, segment VARCHAR,
    partner VARCHAR, stage VARCHAR, open_pipeline INTEGER);
CREATE TABLE intent_signals (record_id VARCHAR, company VARCHAR, website VARCHAR, intent_score INTEGER);
CREATE TABLE firmographics (record_id VARCHAR, company VARCHAR, website VARCHAR, industry VARCHAR, employees INTEGER);
CREATE TABLE contacts (contact_id VARCHAR, website VARCHAR, title VARCHAR, email VARCHAR, phone VARCHAR);
CREATE TABLE product_usage (tenant_id VARCHAR, website VARCHAR, week DATE, active_agents INTEGER, interactions INTEGER);
CREATE TABLE subscriptions (billing_id VARCHAR, crm_id VARCHAR, seats INTEGER, arr INTEGER, renewal_date DATE);
CREATE TABLE steward_decisions (record_id VARCHAR PRIMARY KEY, crm_id VARCHAR, decided_by VARCHAR);
