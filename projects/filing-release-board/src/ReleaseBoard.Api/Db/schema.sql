IF SCHEMA_ID('rb') IS NULL EXEC('CREATE SCHEMA rb');
GO
IF OBJECT_ID('rb.releases') IS NULL
CREATE TABLE rb.releases (
    team_id varchar(20) NOT NULL PRIMARY KEY,
    name nvarchar(100) NOT NULL,
    ship_date nvarchar(40) NOT NULL,
    qa_days int NOT NULL CHECK (qa_days BETWEEN 0 AND 200),
    rollback_plan nvarchar(300) NOT NULL,
    decision_call varchar(5) NULL,
    decision_note nvarchar(300) NULL,
    decided_at datetimeoffset NULL);
GO
IF OBJECT_ID('rb.developers') IS NULL
CREATE TABLE rb.developers (
    team_id varchar(20) NOT NULL REFERENCES rb.releases,
    id varchar(20) NOT NULL,
    seq int NOT NULL,
    name nvarchar(60) NOT NULL,
    skills varchar(100) NOT NULL,
    days int NOT NULL CHECK (days BETWEEN 0 AND 60),
    PRIMARY KEY (team_id, id));
GO
IF OBJECT_ID('rb.work_items') IS NULL
CREATE TABLE rb.work_items (
    team_id varchar(20) NOT NULL REFERENCES rb.releases,
    id varchar(10) NOT NULL,
    priority int NOT NULL,
    title nvarchar(200) NOT NULL,
    kind varchar(20) NOT NULL,
    area nvarchar(60) NOT NULL,
    skill varchar(20) NOT NULL,
    dev_days int NOT NULL,
    qa_days int NOT NULL,
    criteria_agreed bit NOT NULL,
    depends_on varchar(10) NULL,
    vendor nvarchar(100) NULL,
    vendor_ready bit NOT NULL,
    reviewed bit NOT NULL,
    tested bit NOT NULL,
    PRIMARY KEY (team_id, id));
GO
IF OBJECT_ID('rb.defects') IS NULL
CREATE TABLE rb.defects (
    team_id varchar(20) NOT NULL,
    id varchar(10) NOT NULL,
    item_id varchar(10) NOT NULL,
    title nvarchar(200) NOT NULL,
    severity varchar(10) NOT NULL CHECK (severity IN ('critical','high','medium','low')),
    is_open bit NOT NULL,
    PRIMARY KEY (team_id, id),
    FOREIGN KEY (team_id, item_id) REFERENCES rb.work_items);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_defects_open')
CREATE INDEX ix_defects_open ON rb.defects (team_id, item_id) INCLUDE (severity) WHERE is_open = 1;
GO
IF OBJECT_ID('rb.areas') IS NULL
CREATE TABLE rb.areas (
    team_id varchar(20) NOT NULL REFERENCES rb.releases,
    name nvarchar(60) NOT NULL,
    known_by nvarchar(200) NOT NULL,
    PRIMARY KEY (team_id, name));
GO
IF OBJECT_ID('rb.team_only') IS NULL
EXEC('CREATE FUNCTION rb.team_only(@team_id varchar(20)) RETURNS TABLE WITH SCHEMABINDING AS
      RETURN SELECT 1 AS ok WHERE @team_id = CAST(SESSION_CONTEXT(N''team'') AS varchar(20))');
GO
IF NOT EXISTS (SELECT 1 FROM sys.security_policies WHERE name = 'team_isolation')
EXEC('CREATE SECURITY POLICY rb.team_isolation
    ADD FILTER PREDICATE rb.team_only(team_id) ON rb.releases,   ADD BLOCK PREDICATE rb.team_only(team_id) ON rb.releases,
    ADD FILTER PREDICATE rb.team_only(team_id) ON rb.developers, ADD BLOCK PREDICATE rb.team_only(team_id) ON rb.developers,
    ADD FILTER PREDICATE rb.team_only(team_id) ON rb.work_items, ADD BLOCK PREDICATE rb.team_only(team_id) ON rb.work_items,
    ADD FILTER PREDICATE rb.team_only(team_id) ON rb.defects,    ADD BLOCK PREDICATE rb.team_only(team_id) ON rb.defects,
    ADD FILTER PREDICATE rb.team_only(team_id) ON rb.areas,      ADD BLOCK PREDICATE rb.team_only(team_id) ON rb.areas');
