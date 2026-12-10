IF OBJECT_ID('dbo.PlayHistory') IS NULL
CREATE TABLE dbo.PlayHistory (
    Play            varchar(30) NOT NULL PRIMARY KEY,
    SortOrder       int NOT NULL,
    Mailed          int NOT NULL,
    MailedMeetings  int NOT NULL,
    Held            int NOT NULL,
    HeldMeetings    int NOT NULL,
    CONSTRAINT CK_PlayHistory_Counts CHECK (MailedMeetings BETWEEN 0 AND Mailed AND HeldMeetings BETWEEN 0 AND Held)
);
GO
IF OBJECT_ID('dbo.Accounts') IS NULL
CREATE TABLE dbo.Accounts (
    Id               int NOT NULL PRIMARY KEY,
    Company          nvarchar(100) NOT NULL,
    FirstName        nvarchar(50) NOT NULL,
    Role             nvarchar(50) NOT NULL,
    Rep              nvarchar(80) NOT NULL,
    AnnualValue      decimal(12,2) NOT NULL CHECK (AnnualValue >= 0),
    Play             varchar(30) NOT NULL,
    Fact             nvarchar(300) NOT NULL,
    DaysSinceTouch   int NOT NULL,
    DaysSinceLetter  int NULL,
    OptedOut         bit NOT NULL,
    AddressVerified  bit NOT NULL,
    OpenComplaint    bit NOT NULL
);
GO
-- Filtered covering index: the weekly ranking reads only mailable accounts.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Accounts_Mailable')
CREATE INDEX IX_Accounts_Mailable ON dbo.Accounts (Play, AnnualValue DESC)
    INCLUDE (Company, FirstName, Role, Rep, Fact, DaysSinceTouch, DaysSinceLetter)
    WHERE OptedOut = 0 AND AddressVerified = 1 AND OpenComplaint = 0;
