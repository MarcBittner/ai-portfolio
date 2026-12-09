CREATE OR ALTER PROCEDURE dbo.usp_SeedProducts @Json nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DELETE FROM dbo.Products;
    INSERT dbo.Products (Sku, Name, PriceCents, Stock)
    SELECT Sku, Name, PriceCents, Stock
    FROM OPENJSON(@Json) WITH (Sku nvarchar(40) '$.sku', Name nvarchar(100) '$.name', PriceCents bigint '$.priceCents', Stock int '$.stock');
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_PlaceOrder
    @IdempotencyKey nvarchar(64), @CustomerRef nvarchar(40), @Now datetimeoffset(3), @LinesJson nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    BEGIN TRAN;

    DECLARE @id bigint = (SELECT Id FROM dbo.Orders WITH (UPDLOCK, HOLDLOCK) WHERE IdempotencyKey = @IdempotencyKey);
    IF @id IS NOT NULL
    BEGIN
        COMMIT;
        SELECT @id AS OrderId, CAST(1 AS bit) AS Duplicate;
        RETURN;
    END

    DECLARE @req TABLE (LineSeq int NOT NULL, Sku nvarchar(40) NOT NULL, Qty int NOT NULL);
    INSERT @req (LineSeq, Sku, Qty)
    SELECT ROW_NUMBER() OVER (ORDER BY (SELECT NULL)), Sku, Qty
    FROM OPENJSON(@LinesJson) WITH (Sku nvarchar(40) '$.sku', Qty int '$.qty');

    IF NOT EXISTS (SELECT 1 FROM @req) OR EXISTS (SELECT 1 FROM @req WHERE Qty <= 0)
        THROW 50001, N'invalid_lines|An order needs at least one line with a positive quantity', 1;

    DECLARE @bad nvarchar(40) = (SELECT TOP (1) r.Sku FROM @req r LEFT JOIN dbo.Products p ON p.Sku = r.Sku WHERE p.Sku IS NULL);
    IF @bad IS NOT NULL
        THROW 50002, N'unknown_sku|Unknown SKU', 1;

    DECLARE @need TABLE (Sku nvarchar(40) NOT NULL PRIMARY KEY, Qty int NOT NULL);
    INSERT @need SELECT Sku, SUM(Qty) FROM @req GROUP BY Sku;

    SET @bad = (SELECT TOP (1) n.Sku FROM @need n JOIN dbo.Products p WITH (UPDLOCK, ROWLOCK) ON p.Sku = n.Sku WHERE p.Stock < n.Qty ORDER BY n.Sku);
    IF @bad IS NOT NULL
    BEGIN
        DECLARE @msg nvarchar(200) = N'insufficient_stock|Not enough stock for ' + @bad;
        THROW 50003, @msg, 1;
    END

    UPDATE p SET Stock = p.Stock - n.Qty FROM dbo.Products p JOIN @need n ON n.Sku = p.Sku;

    DECLARE @sub bigint = (SELECT SUM(CAST(r.Qty AS bigint) * p.PriceCents) FROM @req r JOIN dbo.Products p ON p.Sku = r.Sku);
    DECLARE @tax bigint = (@sub * 825 + 5000) / 10000;

    INSERT dbo.Orders (IdempotencyKey, CustomerRef, SubtotalCents, TaxCents, CreatedAt) VALUES (@IdempotencyKey, @CustomerRef, @sub, @tax, @Now);
    SET @id = SCOPE_IDENTITY();

    INSERT dbo.OrderLines (OrderId, LineSeq, Sku, Qty, UnitPriceCents)
    SELECT @id, r.LineSeq, r.Sku, r.Qty, p.PriceCents FROM @req r JOIN dbo.Products p ON p.Sku = r.Sku;

    INSERT dbo.Outbox (OrderId, Status, Attempts, DueAt) VALUES (@id, 'Pending', 0, @Now);

    COMMIT;
    SELECT @id AS OrderId, CAST(0 AS bit) AS Duplicate;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_ClaimDue @Batch int, @Now datetimeoffset(3), @LockSeconds int
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @claimed TABLE (OrderId bigint NOT NULL PRIMARY KEY, Attempts int NOT NULL);
    ;WITH due AS (
        SELECT TOP (@Batch) OrderId, Status, DueAt, Attempts
        FROM dbo.Outbox WITH (UPDLOCK, READPAST, ROWLOCK)
        WHERE Status IN ('Pending','InFlight') AND DueAt <= @Now
        ORDER BY DueAt, OrderId
    )
    UPDATE due SET Status = 'InFlight', DueAt = DATEADD(SECOND, @LockSeconds, @Now)
    OUTPUT inserted.OrderId, inserted.Attempts INTO @claimed (OrderId, Attempts);

    SELECT o.Id AS OrderId, o.CustomerRef, o.SubtotalCents, o.TaxCents, c.Attempts
    FROM @claimed c JOIN dbo.Orders o ON o.Id = c.OrderId
    ORDER BY o.Id;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_MarkPosted @OrderId bigint, @ErpDocId varchar(20)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE dbo.Outbox SET Status = 'Posted', ErpDocId = @ErpDocId, LastError = NULL WHERE OrderId = @OrderId;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_MarkFailed @OrderId bigint, @Error nvarchar(max), @NextAttemptAt datetimeoffset(3), @MaxAttempts int
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE dbo.Outbox
    SET Attempts = Attempts + 1,
        LastError = LEFT(@Error, 400),
        Status = CASE WHEN Attempts + 1 >= @MaxAttempts THEN 'DeadLetter' ELSE 'Pending' END,
        DueAt = @NextAttemptAt
    WHERE OrderId = @OrderId;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Requeue @OrderId bigint, @Now datetimeoffset(3)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE dbo.Outbox SET Status = 'Pending', Attempts = 0, DueAt = @Now, ErpDocId = NULL
    WHERE (@OrderId IS NULL AND Status = 'DeadLetter') OR OrderId = @OrderId;
    SELECT @@ROWCOUNT AS Requeued;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_PostJournal @ExternalRef varchar(40), @SubtotalCents bigint, @TaxCents bigint, @Now datetimeoffset(3)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    BEGIN TRAN;
    DECLARE @doc varchar(20) = (SELECT DocId FROM dbo.ErpJournal WITH (UPDLOCK, HOLDLOCK) WHERE ExternalRef = @ExternalRef);
    IF @doc IS NOT NULL
    BEGIN
        COMMIT;
        SELECT @doc AS DocId, CAST(1 AS bit) AS Duplicate;
        RETURN;
    END
    SET @doc = 'JE-' + RIGHT('000000' + CAST(NEXT VALUE FOR dbo.JournalSeq AS varchar(10)), 6);
    INSERT dbo.ErpJournal (DocId, ExternalRef, PostedAt) VALUES (@doc, @ExternalRef, @Now);
    INSERT dbo.ErpJournalLines (DocId, LineSeq, Account, DebitCents, CreditCents) VALUES
        (@doc, 1, '1200', @SubtotalCents + @TaxCents, 0),
        (@doc, 2, '4000', 0, @SubtotalCents),
        (@doc, 3, '2200', 0, @TaxCents);
    COMMIT;
    SELECT @doc AS DocId, CAST(0 AS bit) AS Duplicate;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Reset @CatalogJson nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    BEGIN TRAN;
    DELETE FROM dbo.ErpJournalLines;
    DELETE FROM dbo.ErpJournal;
    DELETE FROM dbo.Outbox;
    DELETE FROM dbo.OrderLines;
    DELETE FROM dbo.Orders;
    DBCC CHECKIDENT ('dbo.Orders', RESEED, 0) WITH NO_INFOMSGS;
    ALTER SEQUENCE dbo.JournalSeq RESTART WITH 1;
    EXEC dbo.usp_SeedProducts @CatalogJson;
    COMMIT;
END
GO
