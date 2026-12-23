CREATE TABLE stg_events (event_id VARCHAR, app_id VARCHAR, borrower_id VARCHAR, status VARCHAR, event_at TIMESTAMP, amount DECIMAL(12,2));
CREATE TABLE stg_offers (offer_id VARCHAR, app_id VARCHAR, lender VARCHAR, apr DECIMAL(5,2), offered_at TIMESTAMP);
CREATE TABLE stg_quotes (quote_id VARCHAR, borrower_id VARCHAR, premium DECIMAL(10,2), bound BOOLEAN, quoted_at TIMESTAMP);
CREATE TABLE stg_borrowers (borrower_id VARCHAR, state VARCHAR, credit_band VARCHAR, changed_at TIMESTAMP);

-- One row per borrower per version of their attributes.
CREATE TABLE dim_borrower (borrower_key INTEGER, borrower_id VARCHAR, state VARCHAR, credit_band VARCHAR,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN);
-- Grain: one row per application.
CREATE TABLE fact_application (app_id VARCHAR PRIMARY KEY, borrower_id VARCHAR, borrower_key INTEGER,
  applied_at TIMESTAMP, offered_at TIMESTAMP, funded_at TIMESTAMP, requested DECIMAL(12,2), funded DECIMAL(12,2),
  offers INTEGER, best_apr DECIMAL(5,2));
CREATE TABLE fact_quote (quote_id VARCHAR PRIMARY KEY, borrower_id VARCHAR, borrower_key INTEGER,
  quoted_at TIMESTAMP, premium DECIMAL(10,2), bound BOOLEAN);

CREATE TABLE seen_event (event_id VARCHAR PRIMARY KEY);
CREATE TABLE seen_offer (offer_id VARCHAR PRIMARY KEY);
CREATE TABLE quarantine (source VARCHAR, record_id VARCHAR, rule VARCHAR, detail VARCHAR);
CREATE TABLE loaded (source VARCHAR PRIMARY KEY, data_through TIMESTAMP);
