IF OBJECT_ID('dbo.Chassis') IS NULL
CREATE TABLE dbo.Chassis (
    Stock        varchar(16)  NOT NULL CONSTRAINT PK_Chassis PRIMARY KEY,
    Model        nvarchar(80) NOT NULL,
    Dealer       nvarchar(80) NOT NULL,
    City         nvarchar(60) NOT NULL,
    GvwrLb       int          NOT NULL,
    CurbLb       int          NOT NULL,
    CabToAxleIn  int          NOT NULL,
    Price        int          NOT NULL,
    Stage        varchar(20)  NOT NULL,
    BodyCode     varchar(16)  NULL,
    LastSequence int          NOT NULL,
    ReservedBy   nvarchar(60) NULL,
    Version      int          NOT NULL
);

-- The primary key is what makes a redelivered upfitter message harmless.
IF OBJECT_ID('dbo.FeedEvent') IS NULL
CREATE TABLE dbo.FeedEvent (
    Id        bigint IDENTITY NOT NULL CONSTRAINT PK_FeedEvent PRIMARY KEY,
    EventId   varchar(64)   NOT NULL,
    Stock     varchar(16)   NOT NULL,
    Sequence  int           NOT NULL,
    Stage     varchar(20)   NOT NULL,
    BodyCode  varchar(16)   NOT NULL,
    Outcome   varchar(12)   NOT NULL,
    Detail    nvarchar(300) NOT NULL
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_FeedEvent_First')
CREATE UNIQUE INDEX UX_FeedEvent_First ON dbo.FeedEvent (EventId) WHERE Outcome <> 'Duplicate';
