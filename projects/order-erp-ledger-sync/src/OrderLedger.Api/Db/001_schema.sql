-- Idempotent: the app applies these scripts on every start, to new and existing databases alike.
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
    IdempotencyKey nvarchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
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
    PostedAt datetimeoffset(3) NOT NULL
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
-- Idempotency keys are opaque: compare them byte for byte, not with the database's case-insensitive collation.
IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID('dbo.Orders') AND name = 'IdempotencyKey' AND collation_name <> 'Latin1_General_100_BIN2')
BEGIN
    SET XACT_ABORT ON;
    BEGIN TRAN;
    ALTER TABLE dbo.Orders DROP CONSTRAINT UQ_Orders_IdempotencyKey;
    ALTER TABLE dbo.Orders ALTER COLUMN IdempotencyKey nvarchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL;
    ALTER TABLE dbo.Orders ADD CONSTRAINT UQ_Orders_IdempotencyKey UNIQUE (IdempotencyKey);
    COMMIT;
END
GO
IF COL_LENGTH('dbo.ErpJournal', 'EntryType') IS NULL
ALTER TABLE dbo.ErpJournal ADD EntryType varchar(10) NOT NULL
    CONSTRAINT DF_ErpJournal_EntryType DEFAULT 'Sale'
    CONSTRAINT CK_ErpJournal_EntryType CHECK (EntryType IN ('Sale','Adjustment'));
GO
-- One sale per external reference (the exactly-once guarantee); any number of adjustments.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_ErpJournal_Sale' AND object_id = OBJECT_ID('dbo.ErpJournal'))
CREATE UNIQUE NONCLUSTERED INDEX UX_ErpJournal_Sale ON dbo.ErpJournal (ExternalRef) WHERE EntryType = 'Sale';
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_ErpJournal_ExternalRef' AND object_id = OBJECT_ID('dbo.ErpJournal'))
CREATE NONCLUSTERED INDEX IX_ErpJournal_ExternalRef ON dbo.ErpJournal (ExternalRef);
GO
IF OBJECT_ID('dbo.UQ_ErpJournal_ExternalRef') IS NOT NULL ALTER TABLE dbo.ErpJournal DROP CONSTRAINT UQ_ErpJournal_ExternalRef;
GO
