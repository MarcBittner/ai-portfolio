-- Azure SQL publish layer for the golden record and its history.
CREATE TABLE dbo.provider_golden_history (
    npi            CHAR(10)      NOT NULL,
    field_name     VARCHAR(64)   NOT NULL,
    field_value    NVARCHAR(400) NOT NULL,
    source_system  VARCHAR(32)   NOT NULL,
    load_batch_id  BIGINT        NOT NULL,
    valid_from     DATE          NOT NULL,
    valid_to       DATE          NULL,
    is_current     BIT           NOT NULL,
    CONSTRAINT pk_provider_golden_history PRIMARY KEY (npi, field_name, valid_from)
);
