-- How the same pipeline would be declared in Snowflake. Not run: the demo has no Snowflake account.
-- Assumes database AUDIENCE, schema RAW, stage LANDING, warehouse LOAD_WH and roles ANALYST, STEWARD.

CREATE PIPE IF NOT EXISTS raw.adobe_hits_pipe AUTO_INGEST = TRUE AS
  COPY INTO raw.adobe_hits (hit_id, visitor_id, hit_at, page, login_email_sha256, loaded_at)
  FROM (SELECT $1, $2, $3, $4, $5, CURRENT_TIMESTAMP() FROM @raw.landing/adobe/)
  FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1);

CREATE STREAM IF NOT EXISTS raw.adobe_hits_new ON TABLE raw.adobe_hits APPEND_ONLY = TRUE;

CREATE TASK IF NOT EXISTS raw.merge_adobe_hits
  WAREHOUSE = load_wh
  SCHEDULE = '15 MINUTE'
  WHEN SYSTEM$STREAM_HAS_DATA('raw.adobe_hits_new')
AS
  MERGE INTO staging.adobe_hits t
  USING (
    SELECT * FROM raw.adobe_hits_new
    WHERE COALESCE(visitor_id, '') <> '' AND hit_at <= loaded_at
    QUALIFY ROW_NUMBER() OVER (PARTITION BY hit_id ORDER BY loaded_at) = 1
  ) s ON t.hit_id = s.hit_id
  WHEN NOT MATCHED THEN INSERT (hit_id, visitor_id, hit_at, page, login_email_sha256, loaded_at)
    VALUES (s.hit_id, s.visitor_id, s.hit_at, s.page, s.login_email_sha256, s.loaded_at);

CREATE MASKING POLICY IF NOT EXISTS raw.mask_email AS (v STRING) RETURNS STRING ->
  CASE WHEN IS_ROLE_IN_SESSION('STEWARD') THEN v ELSE REGEXP_REPLACE(v, '^(.)[^@]*', '\\1***') END;

ALTER TABLE staging.hubspot_contacts MODIFY COLUMN email SET MASKING POLICY raw.mask_email;

CREATE CORTEX SEARCH SERVICE IF NOT EXISTS docs.project_search
  ON chunk
  ATTRIBUTES readers, title
  WAREHOUSE = load_wh
  TARGET_LAG = '1 hour'
AS SELECT chunk, readers, title FROM docs.chunks;
