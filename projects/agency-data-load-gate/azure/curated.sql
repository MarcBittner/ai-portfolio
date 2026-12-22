-- Azure SQL target for publish_curated.
CREATE TABLE curated.facility_month (
    delivery_month              char(7)       NOT NULL,
    facility_id                 varchar(8)    NOT NULL,
    inspections                 int           NOT NULL CHECK (inspections > 0),
    mean_score                  decimal(5, 2) NOT NULL CHECK (mean_score BETWEEN 0 AND 100),
    min_score                   decimal(5, 2) NOT NULL,
    violations                  int           NOT NULL CHECK (violations >= 0),
    violations_per_100_capacity decimal(8, 2) NOT NULL,
    score_z                     decimal(6, 2) NOT NULL,
    last_inspected              date          NOT NULL,
    source_sha256               char(12)      NOT NULL,
    CONSTRAINT pk_facility_month PRIMARY KEY (delivery_month, facility_id)
);
