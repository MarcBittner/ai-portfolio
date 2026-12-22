IF OBJECT_ID('dbo.students') IS NULL
CREATE TABLE dbo.students (
    id varchar(12) NOT NULL PRIMARY KEY,
    name nvarchar(80) NOT NULL,
    program varchar(20) NOT NULL);
GO
IF OBJECT_ID('dbo.handoff_steps') IS NULL
CREATE TABLE dbo.handoff_steps (
    student_id varchar(12) NOT NULL REFERENCES dbo.students(id),
    step tinyint NOT NULL CHECK (step BETWEEN 1 AND 4),
    completed_at datetime2 NOT NULL DEFAULT sysutcdatetime(),
    CONSTRAINT pk_handoff_steps PRIMARY KEY (student_id, step));
GO
IF OBJECT_ID('dbo.handoff_failures') IS NULL
CREATE TABLE dbo.handoff_failures (
    student_id varchar(12) NOT NULL PRIMARY KEY REFERENCES dbo.students(id),
    cause varchar(20) NOT NULL,
    attempts int NOT NULL);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_failures_cause')
CREATE INDEX ix_failures_cause ON dbo.handoff_failures (cause) INCLUDE (attempts);
GO
IF OBJECT_ID('dbo.handoff_log') IS NULL
CREATE TABLE dbo.handoff_log (
    id bigint IDENTITY PRIMARY KEY,
    student_id varchar(12) NOT NULL REFERENCES dbo.students(id),
    line nvarchar(400) NOT NULL,
    INDEX ix_log_student (student_id, id));
GO
IF OBJECT_ID('dbo.fixes') IS NULL
CREATE TABLE dbo.fixes (cause varchar(20) NOT NULL PRIMARY KEY);
GO
IF OBJECT_ID('dbo.decisions') IS NULL
CREATE TABLE dbo.decisions (
    id int NOT NULL PRIMARY KEY CHECK (id = 1),
    option_code varchar(20) NOT NULL,
    reason nvarchar(400) NOT NULL);
GO
CREATE OR ALTER PROCEDURE dbo.usp_complete_step
    @student varchar(12), @step tinyint, @line nvarchar(400)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    BEGIN TRANSACTION;
    -- UPDLOCK + HOLDLOCK: two replays of the same student cannot both pass the check.
    IF EXISTS (SELECT 1 FROM dbo.handoff_steps WITH (UPDLOCK, HOLDLOCK) WHERE student_id = @student AND step = @step)
    BEGIN
        COMMIT;
        SELECT CAST(0 AS bit);
        RETURN;
    END
    INSERT dbo.handoff_steps (student_id, step) VALUES (@student, @step);
    INSERT dbo.handoff_log (student_id, line) VALUES (@student, @line);
    COMMIT;
    SELECT CAST(1 AS bit);
END
