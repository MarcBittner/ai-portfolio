-- Tables and views, as SHOW CREATE TABLE gives them
CREATE TABLE ops_prod.silver.personnel (person_id STRING, full_name STRING, ssn STRING, home_address STRING, unit_id STRING);
CREATE TABLE ops_prod.silver.medical (person_id STRING, profile_code STRING);
CREATE TABLE ops_prod.gold.unit_readiness (unit_id STRING, person_id STRING, full_name STRING, limiting_condition STRING, deployable BOOLEAN);
CREATE TABLE ops_prod.gold.duty_roster (shift_date DATE, unit_id STRING, full_name STRING, phone STRING);
CREATE TABLE ops_prod.gold.parts_forecast (part_no STRING, unit_id STRING, qty_needed INT);
CREATE VIEW ops_prod.share.readiness_extract AS
  SELECT unit_id, full_name, deployable FROM ops_prod.gold.unit_readiness;

ALTER TABLE ops_prod.silver.personnel OWNER TO `svc-ingest`;
ALTER TABLE ops_prod.silver.medical OWNER TO `svc-ingest`;
ALTER TABLE ops_prod.gold.unit_readiness OWNER TO `svc-ingest`;
ALTER TABLE ops_prod.gold.duty_roster OWNER TO `svc-ingest`;
ALTER TABLE ops_prod.gold.parts_forecast OWNER TO `svc-ingest`;
ALTER VIEW ops_prod.share.readiness_extract OWNER TO `svc-ingest`;

-- Tags
ALTER TABLE ops_prod.silver.personnel ALTER COLUMN full_name SET TAGS ('classification' = 'pii');
ALTER TABLE ops_prod.silver.personnel ALTER COLUMN ssn SET TAGS ('classification' = 'pii');
ALTER TABLE ops_prod.silver.medical ALTER COLUMN profile_code SET TAGS ('classification' = 'phi');
ALTER TABLE ops_prod.gold.duty_roster ALTER COLUMN full_name SET TAGS ('classification' = 'pii');
ALTER TABLE ops_prod.gold.duty_roster ALTER COLUMN phone SET TAGS ('classification' = 'pii');

-- Masks: one policy for everything tagged pii, one hand-set mask on the medical code
CREATE FUNCTION ops_prod.gov.redact(val STRING) RETURNS STRING RETURN '[masked]';
CREATE POLICY mask_pii ON CATALOG ops_prod
  COLUMN MASK ops_prod.gov.redact
  TO `account users` EXCEPT `personnel_office`, `pipeline_identities`
  FOR TABLES MATCH COLUMNS has_tag_value('classification', 'pii') AS pii_col
  ON COLUMN pii_col;
CREATE FUNCTION ops_prod.gov.mask_profile(code STRING) RETURNS STRING
  RETURN CASE WHEN is_account_group_member('medical_planners')
                OR is_account_group_member('pipeline_identities') THEN code ELSE NULL END;
ALTER TABLE ops_prod.silver.medical ALTER COLUMN profile_code SET MASK ops_prod.gov.mask_profile;

-- Grants
GRANT USE CATALOG ON CATALOG ops_prod TO `account users`;
GRANT USE SCHEMA, SELECT, MODIFY ON SCHEMA ops_prod.silver TO `pipeline_identities`;
GRANT USE SCHEMA, SELECT, MODIFY ON SCHEMA ops_prod.gold TO `pipeline_identities`;
GRANT USE SCHEMA, SELECT ON SCHEMA ops_prod.gold TO `data_consumers`;
GRANT USE SCHEMA ON SCHEMA ops_prod.gold TO `personnel_office`;
GRANT SELECT ON TABLE ops_prod.gold.duty_roster TO `personnel_office`;
GRANT USE SCHEMA ON SCHEMA ops_prod.silver TO `personnel_office`;
GRANT SELECT ON TABLE ops_prod.silver.personnel TO `personnel_office`;
GRANT SELECT ON TABLE ops_prod.gold.unit_readiness TO `medical_planners`;
GRANT USE SCHEMA ON SCHEMA ops_prod.share TO `training_command`;
GRANT SELECT ON VIEW ops_prod.share.readiness_extract TO `training_command`;
GRANT SELECT ON SCHEMA ops_prod.silver TO `audit_sampling`;
GRANT USE SCHEMA ON SCHEMA ops_prod.silver TO `feed_monitors`;
