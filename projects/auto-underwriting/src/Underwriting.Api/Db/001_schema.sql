-- Idempotent: applied on every start, to new and existing databases alike.
-- Everything lives in schema uw because the database is shared with other applications.
IF SCHEMA_ID('uw') IS NULL EXEC (N'CREATE SCHEMA uw');
GO
IF OBJECT_ID('uw.RuleSet') IS NULL
CREATE TABLE uw.RuleSet (
    Version int NOT NULL CONSTRAINT PK_RuleSet PRIMARY KEY,
    EffectiveFrom datetimeoffset(7) NOT NULL,
    PublishedAt datetimeoffset(7) NULL
);
GO
IF OBJECT_ID('uw.Rule') IS NULL
CREATE TABLE uw.[Rule] (
    Version int NOT NULL CONSTRAINT FK_Rule_RuleSet REFERENCES uw.RuleSet(Version),
    RuleId varchar(40) NOT NULL,
    Name nvarchar(100) NOT NULL,
    Metric varchar(30) NOT NULL,
    Direction varchar(8) NOT NULL CONSTRAINT CK_Rule_Direction CHECK (Direction IN ('AtLeast','AtMost')),
    DeclineBound decimal(19,4) NULL,
    ReferBound decimal(19,4) NULL,
    ConditionBound decimal(19,4) NULL,
    ConditionText nvarchar(200) NULL,
    ReasonCode varchar(40) NOT NULL,
    Rank int NOT NULL,
    CONSTRAINT PK_Rule PRIMARY KEY (Version, RuleId)
);
GO
IF OBJECT_ID('uw.RiskTier') IS NULL
CREATE TABLE uw.RiskTier (
    Version int NOT NULL CONSTRAINT FK_RiskTier_RuleSet REFERENCES uw.RuleSet(Version),
    Name varchar(8) NOT NULL,
    MinScore int NOT NULL,
    AprMinBps int NOT NULL,
    AprMaxBps int NOT NULL,
    CONSTRAINT PK_RiskTier PRIMARY KEY (Version, Name),
    CONSTRAINT CK_RiskTier_Apr CHECK (AprMinBps >= 0 AND AprMaxBps >= AprMinBps)
);
GO
-- The application and its decision record are one immutable row.
-- Only the last four digits and a keyed hash (HMAC-SHA256) of the SSN are stored (data minimisation, GLBA Safeguards Rule, 16 CFR 314.4(c)(6)).
IF OBJECT_ID('uw.Application') IS NULL
CREATE TABLE uw.Application (
    Id bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_Application PRIMARY KEY,
    IdempotencyKey nvarchar(100) COLLATE Latin1_General_100_BIN2 NOT NULL CONSTRAINT UQ_Application_IdempotencyKey UNIQUE,
    RequestHash nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
    ApplicantName nvarchar(200) NOT NULL,
    SsnLast4 varchar(4) NOT NULL CONSTRAINT CK_Application_SsnLast4 CHECK (SsnLast4 LIKE '[0-9][0-9][0-9][0-9]'),
    SsnHash varchar(64) NOT NULL CONSTRAINT CK_Application_SsnHash CHECK (DATALENGTH(SsnHash) = 64),
    LoanAmountCents bigint NOT NULL,
    TermMonths int NOT NULL,
    CollateralValueCents bigint NOT NULL,
    StatedMonthlyIncomeCents bigint NOT NULL,
    SubmittedAt datetimeoffset(7) NOT NULL,
    RuleSetVersion int NOT NULL CONSTRAINT FK_Application_RuleSet REFERENCES uw.RuleSet(Version),
    SystemOutcome varchar(24) NOT NULL CONSTRAINT CK_Application_Outcome CHECK (SystemOutcome IN ('Approve','ApproveWithConditions','Decline','Refer')),
    DecidedAt datetimeoffset(7) NOT NULL,
    InputsJson nvarchar(max) NOT NULL CONSTRAINT CK_Application_Inputs CHECK (ISJSON(InputsJson) = 1),
    PullsJson nvarchar(max) NOT NULL CONSTRAINT CK_Application_Pulls CHECK (ISJSON(PullsJson) = 1),
    ResultJson nvarchar(max) NOT NULL CONSTRAINT CK_Application_Result CHECK (ISJSON(ResultJson) = 1),
    CONSTRAINT CK_Application_Money CHECK (LoanAmountCents >= 0 AND CollateralValueCents >= 0 AND StatedMonthlyIncomeCents >= 0 AND TermMonths > 0)
);
GO
IF OBJECT_ID('uw.ReviewCase') IS NULL
CREATE TABLE uw.ReviewCase (
    Id bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_ReviewCase PRIMARY KEY,
    ApplicationId bigint NOT NULL CONSTRAINT FK_ReviewCase_Application REFERENCES uw.Application(Id),
    Kind varchar(20) NOT NULL CONSTRAINT CK_ReviewCase_Kind CHECK (Kind IN ('PullFailure','DataConflict','PolicyReferral','DeclineOverride')),
    Status varchar(24) NOT NULL CONSTRAINT CK_ReviewCase_Status CHECK (Status IN ('Open','InfoRequested','AwaitingSecondReview','Approved','Declined')),
    RequiresSecondReviewer bit NOT NULL,
    ReasonsJson nvarchar(max) NOT NULL CONSTRAINT CK_ReviewCase_Reasons CHECK (ISJSON(ReasonsJson) = 1),
    CreatedAt datetimeoffset(7) NOT NULL,
    SlaDueAt datetimeoffset(7) NOT NULL,
    ClaimedBy nvarchar(50) COLLATE Latin1_General_100_BIN2 NULL,
    LeaseExpiresAt datetimeoffset(7) NULL,
    FirstReviewer nvarchar(50) COLLATE Latin1_General_100_BIN2 NULL,
    ResolvedBy nvarchar(50) COLLATE Latin1_General_100_BIN2 NULL,
    ResolvedAt datetimeoffset(7) NULL,
    ReasonCodesJson nvarchar(max) NOT NULL CONSTRAINT CK_ReviewCase_ReasonCodes CHECK (ISJSON(ReasonCodesJson) = 1),
    LastActionKey nvarchar(200) COLLATE Latin1_General_100_BIN2 NULL,
    Version int NOT NULL CONSTRAINT CK_ReviewCase_Version CHECK (Version >= 1),
    CONSTRAINT UQ_ReviewCase_Application UNIQUE (ApplicationId),
    CONSTRAINT CK_ReviewCase_Resolution CHECK (
        (Status IN ('Approved','Declined') AND ResolvedBy IS NOT NULL AND ResolvedAt IS NOT NULL)
        OR (Status NOT IN ('Approved','Declined') AND ResolvedBy IS NULL AND ResolvedAt IS NULL)),
    -- Four-eyes: whoever gave the first approval cannot give the second, and a case that needs two cannot be approved by one.
    CONSTRAINT CK_ReviewCase_FourEyes CHECK (
        Status <> 'Approved'
        OR (FirstReviewer IS NULL AND RequiresSecondReviewer = 0)
        OR (FirstReviewer IS NOT NULL AND ResolvedBy IS NOT NULL AND ResolvedBy <> FirstReviewer))
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_ReviewCase_Claimable' AND object_id = OBJECT_ID('uw.ReviewCase'))
CREATE INDEX IX_ReviewCase_Claimable ON uw.ReviewCase (SlaDueAt, Id) INCLUDE (ClaimedBy, LeaseExpiresAt, FirstReviewer)
    WHERE Status IN ('Open','AwaitingSecondReview');
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_ReviewCase_Unresolved' AND object_id = OBJECT_ID('uw.ReviewCase'))
CREATE INDEX IX_ReviewCase_Unresolved ON uw.ReviewCase (SlaDueAt, Id) WHERE Status IN ('Open','InfoRequested','AwaitingSecondReview');
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_ReviewCase_Resolved' AND object_id = OBJECT_ID('uw.ReviewCase'))
CREATE INDEX IX_ReviewCase_Resolved ON uw.ReviewCase (ResolvedAt DESC, Id DESC) WHERE Status IN ('Approved','Declined');
GO
IF OBJECT_ID('uw.Audit') IS NULL
CREATE TABLE uw.Audit (
    Id bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_Audit PRIMARY KEY,
    At datetimeoffset(7) NOT NULL,
    ApplicationId bigint NOT NULL CONSTRAINT FK_Audit_Application REFERENCES uw.Application(Id),
    CaseId bigint NULL CONSTRAINT FK_Audit_ReviewCase REFERENCES uw.ReviewCase(Id),
    Actor nvarchar(50) NOT NULL,
    Action varchar(32) NOT NULL,
    Detail nvarchar(1000) NOT NULL,
    -- Set on writes that must not be applied twice when the client retries after losing the reply.
    RequestToken uniqueidentifier NULL
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Audit_Application' AND object_id = OBJECT_ID('uw.Audit'))
CREATE INDEX IX_Audit_Application ON uw.Audit (ApplicationId, Id DESC);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Audit_RequestToken' AND object_id = OBJECT_ID('uw.Audit'))
CREATE UNIQUE INDEX UX_Audit_RequestToken ON uw.Audit (RequestToken) INCLUDE (CaseId) WHERE RequestToken IS NOT NULL;
GO
-- TRUNCATE TABLE skips triggers, but SQL Server refuses it on a table that a foreign key references. This table stays empty.
IF OBJECT_ID('uw.TruncateGuard') IS NULL
CREATE TABLE uw.TruncateGuard (
    AuditId bigint NULL CONSTRAINT FK_TruncateGuard_Audit REFERENCES uw.Audit(Id),
    Version int NULL,
    RuleId varchar(40) NULL,
    TierName varchar(8) NULL,
    CONSTRAINT FK_TruncateGuard_Rule FOREIGN KEY (Version, RuleId) REFERENCES uw.[Rule](Version, RuleId),
    CONSTRAINT FK_TruncateGuard_RiskTier FOREIGN KEY (Version, TierName) REFERENCES uw.RiskTier(Version, Name),
    CONSTRAINT CK_TruncateGuard_Empty CHECK (1 = 0)
);
GO
-- Published rule sets, decision records and the audit trail cannot be changed (record retention, Regulation B, 12 CFR 1002.12).
-- The 'uw_maintenance' session flag, set by uw.usp_DemoReset, lifts these guards. They stop application bugs,
-- not a login with rights on the tables: production logins get EXECUTE only (deploy/sql/least-privilege.sql).
CREATE OR ALTER TRIGGER uw.trg_Application_Immutable ON uw.Application AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted) AND ISNULL(CAST(SESSION_CONTEXT(N'uw_maintenance') AS int), 0) <> 1
        THROW 51003, N'immutable|Decision records cannot be changed', 1;
END
GO
CREATE OR ALTER TRIGGER uw.trg_Audit_AppendOnly ON uw.Audit AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted) AND ISNULL(CAST(SESSION_CONTEXT(N'uw_maintenance') AS int), 0) <> 1
        THROW 51003, N'immutable|The audit trail is append-only', 1;
END
GO
CREATE OR ALTER TRIGGER uw.trg_ReviewCase_Guard ON uw.ReviewCase AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF ISNULL(CAST(SESSION_CONTEXT(N'uw_maintenance') AS int), 0) = 1 RETURN;
    IF EXISTS (SELECT 1 FROM deleted WHERE Status IN ('Approved','Declined'))
       OR (EXISTS (SELECT 1 FROM deleted) AND NOT EXISTS (SELECT 1 FROM inserted))
        THROW 51003, N'immutable|Resolved cases cannot be changed and no case can be deleted', 1;
    -- Four-eyes depends on these: rewriting the first reviewer would let that person give the second approval too.
    IF EXISTS (SELECT 1 FROM deleted d JOIN inserted i ON i.Id = d.Id
               WHERE i.ApplicationId <> d.ApplicationId OR i.Kind <> d.Kind OR i.RequiresSecondReviewer <> d.RequiresSecondReviewer
                  OR (d.FirstReviewer IS NOT NULL AND (i.FirstReviewer IS NULL OR i.FirstReviewer <> d.FirstReviewer)))
        THROW 51003, N'immutable|The first reviewer and the identity of a case cannot be changed', 1;
    -- The first approval must be an earlier write, or one save could record both people at once.
    IF EXISTS (SELECT 1 FROM deleted d JOIN inserted i ON i.Id = d.Id
               WHERE i.Status = 'Approved' AND i.RequiresSecondReviewer = 1 AND d.FirstReviewer IS NULL)
        THROW 51003, N'immutable|A two-person case needs a first approval before the second', 1;
END
GO
CREATE OR ALTER TRIGGER uw.trg_RuleSet_Immutable ON uw.RuleSet AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted WHERE PublishedAt IS NOT NULL)
        THROW 51003, N'immutable|A published rule set cannot be changed; publish a new version', 1;
END
GO
CREATE OR ALTER TRIGGER uw.trg_Rule_Immutable ON uw.[Rule] AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM uw.RuleSet s WHERE s.PublishedAt IS NOT NULL
               AND s.Version IN (SELECT Version FROM inserted UNION ALL SELECT Version FROM deleted))
        THROW 51003, N'immutable|A published rule set cannot be changed; publish a new version', 1;
END
GO
CREATE OR ALTER TRIGGER uw.trg_RiskTier_Immutable ON uw.RiskTier AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM uw.RuleSet s WHERE s.PublishedAt IS NOT NULL
               AND s.Version IN (SELECT Version FROM inserted UNION ALL SELECT Version FROM deleted))
        THROW 51003, N'immutable|A published rule set cannot be changed; publish a new version', 1;
END
GO
