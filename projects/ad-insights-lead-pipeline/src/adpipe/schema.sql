CREATE TABLE fact_ad_day (
  date TEXT NOT NULL, ad_id TEXT NOT NULL, ad_name TEXT NOT NULL,
  campaign TEXT NOT NULL, adset TEXT NOT NULL,
  spend REAL NOT NULL CHECK (spend >= 0), impressions INTEGER NOT NULL,
  clicks INTEGER NOT NULL, leads INTEGER NOT NULL, loaded_on_run INTEGER NOT NULL,
  PRIMARY KEY (date, ad_id)
);
CREATE TABLE stg_event (source TEXT NOT NULL, event_id TEXT NOT NULL);
CREATE TABLE crm_lead (
  event_id TEXT PRIMARY KEY, ad_id TEXT NOT NULL, click_date TEXT NOT NULL,
  score INTEGER NOT NULL, value REAL NOT NULL
);
CREATE VIEW dim_conversion AS SELECT DISTINCT event_id FROM stg_event;
