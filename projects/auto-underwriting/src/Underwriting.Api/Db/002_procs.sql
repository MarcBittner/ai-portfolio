CREATE OR ALTER VIEW uw.vReviewCase
AS
    SELECT c.Id, c.ApplicationId, c.Kind, c.Status, c.RequiresSecondReviewer, c.ReasonsJson, c.CreatedAt, c.SlaDueAt,
           c.ClaimedBy, c.LeaseExpiresAt, c.FirstReviewer, c.ResolvedBy, c.ResolvedAt, c.ReasonCodesJson, c.LastActionKey, c.Version,
           a.ApplicantName, a.LoanAmountCents
    FROM uw.ReviewCase c JOIN uw.Application a ON a.Id = c.ApplicationId;
GO
CREATE OR ALTER PROCEDURE uw.usp_SeedRuleSet @Json nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @version int = JSON_VALUE(@Json, '$.version');
    BEGIN TRAN;
    IF NOT EXISTS (SELECT 1 FROM uw.RuleSet WITH (UPDLOCK, HOLDLOCK) WHERE Version = @version)
    BEGIN
        INSERT uw.RuleSet (Version, EffectiveFrom)
        VALUES (@version, CAST(JSON_VALUE(@Json, '$.effectiveFrom') AS datetimeoffset(7)));

        INSERT uw.[Rule] (Version, RuleId, Name, Metric, Direction, DeclineBound, ReferBound, ConditionBound, ConditionText, ReasonCode, Rank)
        SELECT @version, Id, Name, Metric, Direction, DeclineBound, ReferBound, ConditionBound, ConditionText, ReasonCode, Rank
        FROM OPENJSON(@Json, '$.rules') WITH (
            Id varchar(40) '$.id', Name nvarchar(100) '$.name', Metric varchar(30) '$.metric', Direction varchar(8) '$.direction',
            DeclineBound decimal(19,4) '$.declineBound', ReferBound decimal(19,4) '$.referBound', ConditionBound decimal(19,4) '$.conditionBound',
            ConditionText nvarchar(200) '$.condition', ReasonCode varchar(40) '$.reasonCode', Rank int '$.rank');

        INSERT uw.RiskTier (Version, Name, MinScore, AprMinBps, AprMaxBps)
        SELECT @version, Name, MinScore, AprMinBps, AprMaxBps
        FROM OPENJSON(@Json, '$.tiers') WITH (
            Name varchar(8) '$.name', MinScore int '$.minScore', AprMinBps int '$.aprMinBps', AprMaxBps int '$.aprMaxBps');

        UPDATE uw.RuleSet SET PublishedAt = SYSDATETIMEOFFSET() WHERE Version = @version;
    END
    COMMIT;
END
GO
CREATE OR ALTER PROCEDURE uw.usp_RuleSets
AS
BEGIN
    SET NOCOUNT ON;
    SELECT Version, EffectiveFrom FROM uw.RuleSet WHERE PublishedAt IS NOT NULL ORDER BY Version;

    SELECT r.Version, r.RuleId, r.Name, r.Metric, r.Direction, r.DeclineBound, r.ReferBound, r.ConditionBound, r.ConditionText, r.ReasonCode, r.Rank
    FROM uw.[Rule] r JOIN uw.RuleSet s ON s.Version = r.Version WHERE s.PublishedAt IS NOT NULL ORDER BY r.Version, r.Rank, r.RuleId;

    SELECT t.Version, t.Name, t.MinScore, t.AprMinBps, t.AprMaxBps
    FROM uw.RiskTier t JOIN uw.RuleSet s ON s.Version = t.Version WHERE s.PublishedAt IS NOT NULL ORDER BY t.Version, t.MinScore DESC;
END
GO
CREATE OR ALTER PROCEDURE uw.usp_FindSubmission @IdempotencyKey nvarchar(100)
AS
BEGIN
    SET NOCOUNT ON;
    SELECT Id, ApplicantName, SsnLast4, LoanAmountCents, TermMonths, CollateralValueCents, StatedMonthlyIncomeCents, SubmittedAt,
           RuleSetVersion, DecidedAt, InputsJson, PullsJson, ResultJson, RequestHash
    FROM uw.Application WHERE IdempotencyKey = @IdempotencyKey;
END
GO
CREATE OR ALTER PROCEDURE uw.usp_GetApplication @Id bigint
AS
BEGIN
    SET NOCOUNT ON;
    SELECT Id, ApplicantName, SsnLast4, LoanAmountCents, TermMonths, CollateralValueCents, StatedMonthlyIncomeCents, SubmittedAt,
           RuleSetVersion, DecidedAt, InputsJson, PullsJson, ResultJson
    FROM uw.Application WHERE Id = @Id;
END
GO
-- Idempotent on @IdempotencyKey. Returns Duplicate, then the stored application with its request hash.
CREATE OR ALTER PROCEDURE uw.usp_Save
    @IdempotencyKey nvarchar(100), @RequestHash nvarchar(128),
    @ApplicantName nvarchar(200), @SsnLast4 varchar(4), @SsnHash varchar(64),
    @LoanAmountCents bigint, @TermMonths int, @CollateralValueCents bigint, @StatedMonthlyIncomeCents bigint,
    @SubmittedAt datetimeoffset(7), @RuleSetVersion int, @SystemOutcome varchar(24), @DecidedAt datetimeoffset(7),
    @InputsJson nvarchar(max), @PullsJson nvarchar(max), @ResultJson nvarchar(max),
    @DecidedDetail nvarchar(1000),
    @CaseKind varchar(20), @RequiresSecondReviewer bit, @ReasonsJson nvarchar(max), @SlaDueAt datetimeoffset(7), @RoutedDetail nvarchar(1000),
    @Cap int
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    BEGIN TRAN;
    -- One submission at a time: makes both the key check and the cap count race-free.
    DECLARE @lock int;
    EXEC @lock = sys.sp_getapplock @Resource = N'uw.submit', @LockMode = 'Exclusive', @LockTimeout = 10000;
    IF @lock < 0 THROW 51002, N'busy|Timed out waiting to save', 1;

    IF EXISTS (SELECT 1 FROM uw.Application WHERE IdempotencyKey = @IdempotencyKey)
    BEGIN
        SELECT CAST(1 AS bit) AS Duplicate;
        EXEC uw.usp_FindSubmission @IdempotencyKey;
        COMMIT;
        RETURN;
    END

    -- No cap outside the demo, and then no count: it would scan the table while every other submit waits.
    IF @Cap < 2147483647 AND (SELECT COUNT(*) FROM uw.Application) >= @Cap
        THROW 51001, N'demo_cap|The demo is full', 1;

    INSERT uw.Application (IdempotencyKey, RequestHash, ApplicantName, SsnLast4, SsnHash, LoanAmountCents, TermMonths,
        CollateralValueCents, StatedMonthlyIncomeCents, SubmittedAt, RuleSetVersion, SystemOutcome, DecidedAt, InputsJson, PullsJson, ResultJson)
    VALUES (@IdempotencyKey, @RequestHash, @ApplicantName, @SsnLast4, @SsnHash, @LoanAmountCents, @TermMonths,
        @CollateralValueCents, @StatedMonthlyIncomeCents, @SubmittedAt, @RuleSetVersion, @SystemOutcome, @DecidedAt, @InputsJson, @PullsJson, @ResultJson);
    DECLARE @id bigint = SCOPE_IDENTITY();

    INSERT uw.Audit (At, ApplicationId, Actor, Action, Detail) VALUES (@SubmittedAt, @id, N'applicant', 'submitted', N'Application received');
    INSERT uw.Audit (At, ApplicationId, Actor, Action, Detail) VALUES (@DecidedAt, @id, N'system', 'decided', @DecidedDetail);

    IF @CaseKind IS NOT NULL
    BEGIN
        INSERT uw.ReviewCase (ApplicationId, Kind, Status, RequiresSecondReviewer, ReasonsJson, CreatedAt, SlaDueAt, ReasonCodesJson, Version)
        VALUES (@id, @CaseKind, 'Open', @RequiresSecondReviewer, @ReasonsJson, @SubmittedAt, @SlaDueAt, N'[]', 1);
        DECLARE @case bigint = SCOPE_IDENTITY();
        INSERT uw.Audit (At, ApplicationId, CaseId, Actor, Action, Detail) VALUES (@DecidedAt, @id, @case, N'system', 'routed', @RoutedDetail);
    END
    -- Read back before the commit: after it, a demo reset can delete the row first.
    SELECT CAST(0 AS bit) AS Duplicate;
    EXEC uw.usp_FindSubmission @IdempotencyKey;
    COMMIT;
END
GO
CREATE OR ALTER PROCEDURE uw.usp_Applications @Take int
AS
BEGIN
    SET NOCOUNT ON;
    SELECT TOP (@Take) a.Id, a.ApplicantName, a.LoanAmountCents, a.SystemOutcome, c.Status, a.SubmittedAt
    FROM uw.Application a LEFT JOIN uw.ReviewCase c ON c.ApplicationId = a.Id
    ORDER BY a.Id DESC;
END
GO
CREATE OR ALTER PROCEDURE uw.usp_Queue @Take int
AS
BEGIN
    SET NOCOUNT ON;
    SELECT TOP (@Take) Id, ApplicationId, Kind, Status, RequiresSecondReviewer, ReasonsJson, CreatedAt, SlaDueAt, ClaimedBy, LeaseExpiresAt,
           FirstReviewer, ResolvedBy, ResolvedAt, ReasonCodesJson, LastActionKey, Version, ApplicantName, LoanAmountCents
    FROM (
        SELECT * FROM (
            SELECT TOP (@Take) 0 AS Section, ROW_NUMBER() OVER (ORDER BY SlaDueAt, Id) AS Seq, *
            FROM uw.vReviewCase WHERE Status IN ('Open','InfoRequested','AwaitingSecondReview')
            ORDER BY SlaDueAt, Id) unresolved
        UNION ALL
        SELECT * FROM (
            SELECT TOP (@Take) 1 AS Section, ROW_NUMBER() OVER (ORDER BY ResolvedAt DESC, Id DESC) AS Seq, *
            FROM uw.vReviewCase WHERE Status IN ('Approved','Declined')
            ORDER BY ResolvedAt DESC, Id DESC) resolved
    ) q
    ORDER BY Section, Seq;
END
GO
CREATE OR ALTER PROCEDURE uw.usp_GetCase @Id bigint
AS
BEGIN
    SET NOCOUNT ON;
    SELECT Id, ApplicationId, Kind, Status, RequiresSecondReviewer, ReasonsJson, CreatedAt, SlaDueAt, ClaimedBy, LeaseExpiresAt,
           FirstReviewer, ResolvedBy, ResolvedAt, ReasonCodesJson, LastActionKey, Version, ApplicantName, LoanAmountCents
    FROM uw.vReviewCase WHERE Id = @Id;
END
GO
-- UPDLOCK + READPAST lets parallel reviewers claim different cases without blocking each other.
-- A retry with the same @RequestToken returns the case already claimed instead of claiming a second one.
CREATE OR ALTER PROCEDURE uw.usp_ClaimNext @Reviewer nvarchar(50), @Now datetimeoffset(7), @LeaseExpiresAt datetimeoffset(7), @RequestToken uniqueidentifier
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @id bigint = (SELECT CaseId FROM uw.Audit WHERE RequestToken = @RequestToken AND RequestToken IS NOT NULL);
    IF @id IS NULL
    BEGIN
        DECLARE @claimed TABLE (Id bigint NOT NULL, ApplicationId bigint NOT NULL);
        BEGIN TRAN;
        ;WITH next AS (
            SELECT TOP (1) Id, ApplicationId, ClaimedBy, LeaseExpiresAt, Version
            FROM uw.ReviewCase WITH (UPDLOCK, READPAST, ROWLOCK, INDEX (IX_ReviewCase_Claimable))
            WHERE Status IN ('Open','AwaitingSecondReview')
              AND (ClaimedBy IS NULL OR LeaseExpiresAt IS NULL OR LeaseExpiresAt <= @Now)
              AND (FirstReviewer IS NULL OR FirstReviewer <> @Reviewer)
            ORDER BY SlaDueAt, Id
        )
        UPDATE next SET ClaimedBy = @Reviewer, LeaseExpiresAt = @LeaseExpiresAt, Version = Version + 1
        OUTPUT inserted.Id, inserted.ApplicationId INTO @claimed (Id, ApplicationId);

        INSERT uw.Audit (At, ApplicationId, CaseId, Actor, Action, Detail, RequestToken)
        SELECT @Now, ApplicationId, Id, @Reviewer, 'claimed', N'Claimed the next case', @RequestToken FROM @claimed;
        COMMIT;
        SET @id = (SELECT Id FROM @claimed);
    END
    EXEC uw.usp_GetCase @id;
END
GO
-- Compare-and-swap on Version; the audit row commits with the change or not at all.
CREATE OR ALTER PROCEDURE uw.usp_SaveCase
    @Id bigint, @ExpectedVersion int, @Version int, @Status varchar(24), @ClaimedBy nvarchar(50), @LeaseExpiresAt datetimeoffset(7),
    @FirstReviewer nvarchar(50), @ResolvedBy nvarchar(50), @ResolvedAt datetimeoffset(7), @ReasonCodesJson nvarchar(max), @LastActionKey nvarchar(200),
    @At datetimeoffset(7), @Actor nvarchar(50), @Action varchar(32), @Detail nvarchar(1000), @RequestToken uniqueidentifier
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @saved bit = 0;
    BEGIN TRAN;
    UPDATE uw.ReviewCase
    SET Status = @Status, ClaimedBy = @ClaimedBy, LeaseExpiresAt = @LeaseExpiresAt, FirstReviewer = @FirstReviewer, ResolvedBy = @ResolvedBy,
        ResolvedAt = @ResolvedAt, ReasonCodesJson = @ReasonCodesJson, LastActionKey = @LastActionKey, Version = @Version
    WHERE Id = @Id AND Version = @ExpectedVersion;
    IF @@ROWCOUNT = 1
    BEGIN
        INSERT uw.Audit (At, ApplicationId, CaseId, Actor, Action, Detail, RequestToken)
        SELECT @At, ApplicationId, Id, @Actor, @Action, @Detail, @RequestToken FROM uw.ReviewCase WHERE Id = @Id;
        SET @saved = 1;
    END
    ELSE IF EXISTS (SELECT 1 FROM uw.Audit WHERE RequestToken = @RequestToken AND RequestToken IS NOT NULL)
        SET @saved = 1;
    COMMIT;
    SELECT @saved AS Saved;
END
GO
CREATE OR ALTER PROCEDURE uw.usp_OpenOverride
    @ApplicationId bigint, @Reviewer nvarchar(50), @Reason nvarchar(1000), @ReasonsJson nvarchar(max),
    @Now datetimeoffset(7), @SlaDueAt datetimeoffset(7), @RequestToken uniqueidentifier
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    BEGIN TRAN;
    -- The update lock on the application makes concurrent requests queue here.
    DECLARE @outcome varchar(24) = (SELECT SystemOutcome FROM uw.Application WITH (UPDLOCK, ROWLOCK) WHERE Id = @ApplicationId);
    DECLARE @id bigint = (SELECT CaseId FROM uw.Audit WHERE RequestToken = @RequestToken AND RequestToken IS NOT NULL);
    IF @id IS NULL
    BEGIN
        IF @outcome IS NULL THROW 51004, N'not_found|No such application', 1;
        IF @outcome <> 'Decline' THROW 51005, N'not_declined|Only a system decline can be overridden', 1;
        IF EXISTS (SELECT 1 FROM uw.ReviewCase WHERE ApplicationId = @ApplicationId)
            THROW 51006, N'override_exists|An override was already requested for this application', 1;

        INSERT uw.ReviewCase (ApplicationId, Kind, Status, RequiresSecondReviewer, ReasonsJson, CreatedAt, SlaDueAt, FirstReviewer, ReasonCodesJson, Version)
        VALUES (@ApplicationId, 'DeclineOverride', 'AwaitingSecondReview', 1, @ReasonsJson, @Now, @SlaDueAt, @Reviewer, N'[]', 1);
        SET @id = SCOPE_IDENTITY();
        INSERT uw.Audit (At, ApplicationId, CaseId, Actor, Action, Detail, RequestToken)
        VALUES (@Now, @ApplicationId, @id, @Reviewer, 'override_requested', @Reason, @RequestToken);
    END
    EXEC uw.usp_GetCase @id;
    COMMIT;
END
GO
CREATE OR ALTER PROCEDURE uw.usp_Audit @ApplicationId bigint, @Take int
AS
BEGIN
    SET NOCOUNT ON;
    -- Two statements so each gets its own index.
    IF @ApplicationId IS NULL
        SELECT TOP (@Take) Id, At, ApplicationId, CaseId, Actor, Action, Detail FROM uw.Audit ORDER BY Id DESC;
    ELSE
        SELECT TOP (@Take) Id, At, ApplicationId, CaseId, Actor, Action, Detail FROM uw.Audit WHERE ApplicationId = @ApplicationId ORDER BY Id DESC;
END
GO
-- Demo only: destroys decision records and the audit trail. deploy/sql/least-privilege.sql denies it.
CREATE OR ALTER PROCEDURE uw.usp_DemoReset
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    -- If the table locks below deadlock with a request in flight, the reset is the one retried.
    SET DEADLOCK_PRIORITY LOW;
    BEGIN TRY
        EXEC sys.sp_set_session_context N'uw_maintenance', 1;
        BEGIN TRAN;
        DECLARE @lock int;
        EXEC @lock = sys.sp_getapplock @Resource = N'uw.submit', @LockMode = 'Exclusive', @LockTimeout = 10000;
        IF @lock < 0 THROW 51002, N'busy|Timed out waiting to reset', 1;
        -- Claims and case saves do not take that lock: without these, rows they insert mid-reset break the foreign keys.
        DECLARE @n int;
        SELECT @n = COUNT(*) FROM uw.ReviewCase WITH (TABLOCKX, HOLDLOCK);
        SELECT @n = COUNT(*) FROM uw.Application WITH (TABLOCKX, HOLDLOCK);
        SELECT @n = COUNT(*) FROM uw.Audit WITH (TABLOCKX, HOLDLOCK);
        DELETE FROM uw.Audit;
        DELETE FROM uw.ReviewCase;
        DELETE FROM uw.Application;
        -- RESEED 0 on a table that has never held a row would make the next id 0.
        IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('uw.Audit') AND last_value IS NOT NULL)
            DBCC CHECKIDENT ('uw.Audit', RESEED, 0) WITH NO_INFOMSGS;
        IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('uw.ReviewCase') AND last_value IS NOT NULL)
            DBCC CHECKIDENT ('uw.ReviewCase', RESEED, 0) WITH NO_INFOMSGS;
        IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('uw.Application') AND last_value IS NOT NULL)
            DBCC CHECKIDENT ('uw.Application', RESEED, 0) WITH NO_INFOMSGS;
        COMMIT;
        EXEC sys.sp_set_session_context N'uw_maintenance', 0;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK;
        EXEC sys.sp_set_session_context N'uw_maintenance', 0;
        THROW;
    END CATCH
END
GO
