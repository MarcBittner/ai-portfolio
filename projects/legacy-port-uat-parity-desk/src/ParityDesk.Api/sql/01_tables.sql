CREATE TABLE dbo.RuleParameter
(
    Name  varchar(40)   NOT NULL CONSTRAINT PK_RuleParameter PRIMARY KEY,
    Value decimal(12,4) NOT NULL
);

INSERT dbo.RuleParameter (Name, Value)
VALUES ('rate_per_week', 0.02), ('max_weeks', 10), ('recoup_cap', 0.25);

CREATE TABLE dbo.Claim
(
    ClaimId          varchar(10)   NOT NULL CONSTRAINT PK_Claim PRIMARY KEY,
    Title            nvarchar(100) NOT NULL,
    Monthly          decimal(12,2) NOT NULL CONSTRAINT CK_Claim_Monthly CHECK (Monthly >= 0),
    WeeksLate        int           NOT NULL CONSTRAINT CK_Claim_WeeksLate CHECK (WeeksLate >= 0),
    Waiver           bit           NOT NULL,
    PriorOverpayment decimal(12,2) NOT NULL CONSTRAINT CK_Claim_Prior CHECK (PriorOverpayment >= 0)
);

CREATE TABLE dbo.ExpectedOutcome
(
    ClaimId     varchar(10)   NOT NULL CONSTRAINT PK_ExpectedOutcome PRIMARY KEY
                              CONSTRAINT FK_ExpectedOutcome_Claim REFERENCES dbo.Claim,
    Reduction   decimal(12,2) NOT NULL,
    Net         decimal(12,2) NOT NULL,
    Recovery    decimal(12,2) NOT NULL,
    Paid        decimal(12,2) NOT NULL,
    RefreshedAt datetime2(0)  NOT NULL CONSTRAINT DF_ExpectedOutcome_At DEFAULT SYSUTCDATETIME()
);

CREATE TABLE dbo.ParityRun
(
    RunId      int IDENTITY NOT NULL CONSTRAINT PK_ParityRun PRIMARY KEY,
    RunAt      datetime2(0) NOT NULL CONSTRAINT DF_ParityRun_At DEFAULT SYSUTCDATETIME(),
    Claims     int          NOT NULL,
    Mismatches int          NOT NULL
);

CREATE TABLE dbo.ParityResult
(
    RunId        int           NOT NULL CONSTRAINT FK_ParityResult_Run REFERENCES dbo.ParityRun ON DELETE CASCADE,
    ClaimId      varchar(10)   NOT NULL CONSTRAINT FK_ParityResult_Claim REFERENCES dbo.Claim,
    ExpectedPaid decimal(12,2) NOT NULL,
    PortedPaid   decimal(12,2) NULL,
    IsMatch      bit           NOT NULL,
    CONSTRAINT PK_ParityResult PRIMARY KEY (RunId, ClaimId)
);

CREATE INDEX IX_ParityResult_Mismatch ON dbo.ParityResult (RunId)
    INCLUDE (ExpectedPaid, PortedPaid) WHERE IsMatch = 0;
