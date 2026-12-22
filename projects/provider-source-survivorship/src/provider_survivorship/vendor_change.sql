-- Vendor team pull request: practitioner load tables
CREATE TABLE dbo.PractitionerStaging (
    NPI              CHAR(10),
    full_name        NVARCHAR(MAX),
    date_of_birth    DATE,
    match_score      FLOAT,
    load_batch_id    BIGINT
);

CREATE TABLE dbo.practitioner_address_history (
    npi              CHAR(10)      NOT NULL,
    address_line     NVARCHAR(200) NOT NULL,
    source_system    VARCHAR(32)   NOT NULL,
    load_batch_id    BIGINT        NOT NULL,
    valid_from       DATE          NOT NULL,
    CONSTRAINT pk_addr PRIMARY KEY (npi, valid_from)
);
