IF OBJECT_ID('dbo.Products') IS NULL
CREATE TABLE dbo.Products (
    Sku nvarchar(40) NOT NULL CONSTRAINT PK_Products PRIMARY KEY,
    Name nvarchar(100) NOT NULL,
    PriceCents bigint NOT NULL,
    Stock int NOT NULL CONSTRAINT CK_Products_Stock CHECK (Stock >= 0)
);
GO
IF OBJECT_ID('dbo.Orders') IS NULL
CREATE TABLE dbo.Orders (
    Id bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_Orders PRIMARY KEY,
    IdempotencyKey nvarchar(64) NOT NULL,
    CustomerRef nvarchar(40) NOT NULL,
    SubtotalCents bigint NOT NULL,
    TaxCents bigint NOT NULL,
    CreatedAt datetimeoffset(3) NOT NULL,
    CONSTRAINT UQ_Orders_IdempotencyKey UNIQUE (IdempotencyKey)
);
GO
IF OBJECT_ID('dbo.OrderLines') IS NULL
CREATE TABLE dbo.OrderLines (
    OrderId bigint NOT NULL CONSTRAINT FK_OrderLines_Orders REFERENCES dbo.Orders(Id),
    LineSeq int NOT NULL,
    Sku nvarchar(40) NOT NULL CONSTRAINT FK_OrderLines_Products REFERENCES dbo.Products(Sku),
    Qty int NOT NULL CONSTRAINT CK_OrderLines_Qty CHECK (Qty > 0),
    UnitPriceCents bigint NOT NULL,
    CONSTRAINT PK_OrderLines PRIMARY KEY (OrderId, LineSeq)
);
GO
IF OBJECT_ID('dbo.Outbox') IS NULL
CREATE TABLE dbo.Outbox (
    OrderId bigint NOT NULL CONSTRAINT PK_Outbox PRIMARY KEY CONSTRAINT FK_Outbox_Orders REFERENCES dbo.Orders(Id),
    Status varchar(12) NOT NULL CONSTRAINT CK_Outbox_Status CHECK (Status IN ('Pending','InFlight','Posted','DeadLetter')),
    Attempts int NOT NULL CONSTRAINT DF_Outbox_Attempts DEFAULT 0,
    DueAt datetimeoffset(3) NOT NULL,
    LastError nvarchar(400) NULL,
    ErpDocId varchar(20) NULL
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_Outbox_Due' AND object_id = OBJECT_ID('dbo.Outbox'))
CREATE NONCLUSTERED INDEX IX_Outbox_Due ON dbo.Outbox (DueAt, OrderId) WHERE Status IN ('Pending','InFlight');
GO
IF OBJECT_ID('dbo.ErpJournal') IS NULL
CREATE TABLE dbo.ErpJournal (
    DocId varchar(20) NOT NULL CONSTRAINT PK_ErpJournal PRIMARY KEY,
    ExternalRef varchar(40) NOT NULL,
    PostedAt datetimeoffset(3) NOT NULL,
    CONSTRAINT UQ_ErpJournal_ExternalRef UNIQUE (ExternalRef)
);
GO
IF OBJECT_ID('dbo.ErpJournalLines') IS NULL
CREATE TABLE dbo.ErpJournalLines (
    DocId varchar(20) NOT NULL CONSTRAINT FK_ErpJournalLines_ErpJournal REFERENCES dbo.ErpJournal(DocId),
    LineSeq int NOT NULL,
    Account varchar(8) NOT NULL,
    DebitCents bigint NOT NULL,
    CreditCents bigint NOT NULL,
    CONSTRAINT PK_ErpJournalLines PRIMARY KEY (DocId, LineSeq)
);
GO
IF OBJECT_ID('dbo.JournalSeq') IS NULL
CREATE SEQUENCE dbo.JournalSeq AS int START WITH 1 INCREMENT BY 1;
GO
IF COL_LENGTH('dbo.Orders', 'RequestHash') IS NULL ALTER TABLE dbo.Orders ADD RequestHash binary(32) NULL;
GO
IF COL_LENGTH('dbo.Outbox', 'UpdatedAt') IS NULL ALTER TABLE dbo.Outbox ADD UpdatedAt datetimeoffset(3) NULL;
GO
IF OBJECT_ID('dbo.CK_Products_Price') IS NULL ALTER TABLE dbo.Products WITH CHECK ADD CONSTRAINT CK_Products_Price CHECK (PriceCents >= 0);
GO
IF OBJECT_ID('dbo.CK_Orders_Amounts') IS NULL ALTER TABLE dbo.Orders WITH CHECK ADD CONSTRAINT CK_Orders_Amounts CHECK (SubtotalCents >= 0 AND TaxCents >= 0);
GO
IF OBJECT_ID('dbo.CK_ErpJournalLines_Amounts') IS NULL ALTER TABLE dbo.ErpJournalLines WITH CHECK ADD CONSTRAINT CK_ErpJournalLines_Amounts CHECK (DebitCents >= 0 AND CreditCents >= 0 AND (DebitCents = 0 OR CreditCents = 0));
GO
