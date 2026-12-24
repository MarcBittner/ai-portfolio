-- Run with a role that may create these objects and bind a public service endpoint.
CREATE DATABASE IF NOT EXISTS PRICE_APPROVAL;
CREATE SCHEMA IF NOT EXISTS PRICE_APPROVAL.APP;
USE SCHEMA PRICE_APPROVAL.APP;
CREATE WAREHOUSE IF NOT EXISTS PRICE_APPROVAL_WH WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60;
CREATE IMAGE REPOSITORY IF NOT EXISTS images;
CREATE STAGE IF NOT EXISTS specs;
CREATE COMPUTE POOL IF NOT EXISTS price_approval_pool
  MIN_NODES = 1 MAX_NODES = 1 INSTANCE_FAMILY = CPU_X64_XS;

-- Then: run 01_tables.sql, 02_views.sql and 03_seed.sql; replace the demo usernames with real
-- Snowflake user names; push the linux/amd64 image to the repository; PUT spcs/service.yaml @specs.
CREATE SERVICE IF NOT EXISTS price_approval
  IN COMPUTE POOL price_approval_pool
  FROM @specs
  SPECIFICATION_FILE = 'service.yaml';

CREATE ROLE IF NOT EXISTS price_approval_user;
GRANT USAGE ON DATABASE PRICE_APPROVAL TO ROLE price_approval_user;
GRANT USAGE ON SCHEMA PRICE_APPROVAL.APP TO ROLE price_approval_user;
GRANT SERVICE ROLE price_approval!ALL_ENDPOINTS_USAGE TO ROLE price_approval_user;
SHOW ENDPOINTS IN SERVICE price_approval;
