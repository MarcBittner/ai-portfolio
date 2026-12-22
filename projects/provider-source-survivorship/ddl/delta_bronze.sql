-- Databricks bronze: one row per asserted value, append only.
CREATE TABLE IF NOT EXISTS provider.bronze.source_assertion (
    npi            STRING NOT NULL,
    field_name     STRING NOT NULL,
    field_value    STRING,
    source_system  STRING NOT NULL,
    load_batch_id  BIGINT NOT NULL,
    file_name      STRING NOT NULL,
    row_num        INT    NOT NULL,
    observed_date  DATE   NOT NULL,
    CONSTRAINT pk_source_assertion PRIMARY KEY (load_batch_id, file_name, row_num, field_name)
) USING DELTA;
