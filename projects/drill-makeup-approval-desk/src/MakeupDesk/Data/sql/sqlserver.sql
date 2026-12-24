-- T-SQL for SQL Server 2022. Batches are split on GO; every batch can be run again.
IF OBJECT_ID('dbo.Member') IS NULL
CREATE TABLE dbo.Member (
    Id       int           NOT NULL CONSTRAINT PK_Member PRIMARY KEY,
    Name     nvarchar(60)  NOT NULL CONSTRAINT UQ_Member_Name UNIQUE,
    Role     varchar(10)   NOT NULL CONSTRAINT CK_Member_Role CHECK (Role IN ('Approver', 'Clerk', 'Member')),
    IdNumber varchar(20)   NOT NULL
);
GO
IF OBJECT_ID('dbo.Duty') IS NULL
CREATE TABLE dbo.Duty (
    MemberId int         NOT NULL CONSTRAINT FK_Duty_Member REFERENCES dbo.Member (Id),
    Day      date        NOT NULL,
    Kind     varchar(10) NOT NULL CONSTRAINT CK_Duty_Kind CHECK (Kind IN ('Drill', 'Orders')),
    Periods  int         NOT NULL,
    CONSTRAINT PK_Duty PRIMARY KEY (MemberId, Day, Kind)
);
GO
IF OBJECT_ID('dbo.MakeupDay') IS NULL
CREATE TABLE dbo.MakeupDay (
    Day        date         NOT NULL CONSTRAINT PK_MakeupDay PRIMARY KEY,
    Supervisor nvarchar(60) NOT NULL,
    Seats      int          NOT NULL CONSTRAINT CK_MakeupDay_Seats CHECK (Seats BETWEEN 0 AND 20)
);
GO
IF OBJECT_ID('dbo.UnitRules') IS NULL
CREATE TABLE dbo.UnitRules (WindowDays int NOT NULL, HoursPerPeriod int NOT NULL);
GO
IF OBJECT_ID('dbo.Request') IS NULL
CREATE TABLE dbo.Request (
    Id        int           NOT NULL CONSTRAINT PK_Request PRIMARY KEY,
    MemberId  int           NOT NULL CONSTRAINT FK_Request_Member REFERENCES dbo.Member (Id),
    Missed    date          NOT NULL,
    Periods   int           NOT NULL CONSTRAINT CK_Request_Periods CHECK (Periods IN (1, 2)),
    Excused   bit           NOT NULL,
    Reason    nvarchar(200) NOT NULL,
    Day       date          NOT NULL,
    Starts    time(0)       NOT NULL,
    Ends      time(0)       NOT NULL,
    Status    varchar(10)   NOT NULL CONSTRAINT CK_Request_Status CHECK (Status IN ('Open', 'Approved', 'Returned')),
    Version   int           NOT NULL,
    DecidedBy nvarchar(60)  NULL,
    Note      nvarchar(300) NULL
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Request_OneDayEach')
CREATE UNIQUE INDEX UX_Request_OneDayEach ON dbo.Request (MemberId, Day) WHERE Status = 'Approved';
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Request_MadeUpOnce')
CREATE UNIQUE INDEX UX_Request_MadeUpOnce ON dbo.Request (MemberId, Missed) WHERE Status <> 'Returned';
GO
IF OBJECT_ID('dbo.AuditLine') IS NULL
CREATE TABLE dbo.AuditLine (
    Id   int           NOT NULL IDENTITY CONSTRAINT PK_AuditLine PRIMARY KEY,
    At   datetime2(0)  NOT NULL,
    Who  nvarchar(60)  NOT NULL,
    What nvarchar(400) NOT NULL
);
GO
-- One decision at a time for the whole unit, whichever web server it came from: whether a seat may be given
-- away depends on every other open request, so a lock on the one request would not be enough.
CREATE OR ALTER PROCEDURE dbo.usp_BeginDecision AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @got int;
    EXEC @got = sp_getapplock @Resource = 'makeup-decision', @LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 5000;
    IF @got < 0 THROW 50503, 'Another decision is still being saved.', 1;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_SaveRequest
    @Id int, @Version int, @Status varchar(10), @Day date, @Starts time(0), @Ends time(0),
    @DecidedBy nvarchar(60) = NULL, @Note nvarchar(300) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE dbo.Request
       SET Status = @Status, Day = @Day, Starts = @Starts, Ends = @Ends,
           DecidedBy = @DecidedBy, Note = @Note, Version = Version + 1
     WHERE Id = @Id AND Version = @Version;
    IF @@ROWCOUNT = 0 THROW 50409, 'The request changed since it was read.', 1;

    -- The application has checked this already. The table is still guarded when something else calls it.
    IF @Status = 'Approved'
       AND (SELECT COUNT(*) FROM dbo.Request WHERE Day = @Day AND Status = 'Approved')
         > ISNULL((SELECT Seats FROM dbo.MakeupDay WHERE Day = @Day), 0)
        THROW 50410, 'No seat is left on that day.', 1;
END
