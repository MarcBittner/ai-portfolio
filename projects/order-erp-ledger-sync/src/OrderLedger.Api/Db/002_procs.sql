-- Double entry, enforced by the database: every journal balances, and posted journals are append-only.
-- Only the demo fault and reset procedures set the 'ledger_maintenance' session flag.
CREATE OR ALTER TRIGGER dbo.trg_ErpJournalLines_Guard ON dbo.ErpJournalLines AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF ISNULL(CAST(SESSION_CONTEXT(N'ledger_maintenance') AS int), 0) <> 1
       AND (EXISTS (SELECT 1 FROM deleted)
            OR EXISTS (SELECT 1 FROM dbo.ErpJournalLines l
                       WHERE l.DocId IN (SELECT DocId FROM inserted)
                         AND NOT EXISTS (SELECT 1 FROM inserted i WHERE i.DocId = l.DocId AND i.LineSeq = l.LineSeq)))
        THROW 50006, N'ledger_immutable|Posted journals cannot be changed; post an adjusting entry', 1;
    IF EXISTS (SELECT 1 FROM dbo.ErpJournalLines
               WHERE DocId IN (SELECT DocId FROM inserted UNION SELECT DocId FROM deleted)
               GROUP BY DocId HAVING SUM(DebitCents) <> SUM(CreditCents))
        THROW 50007, N'unbalanced_journal|Journal debits and credits differ', 1;
END
GO
CREATE OR ALTER TRIGGER dbo.trg_ErpJournal_Guard ON dbo.ErpJournal AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted) AND ISNULL(CAST(SESSION_CONTEXT(N'ledger_maintenance') AS int), 0) <> 1
        THROW 50006, N'ledger_immutable|Posted journals cannot be changed; post an adjusting entry', 1;
END
GO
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
CREATE OR ALTER PROCEDURE dbo.usp_SeedProductsIfEmpty @Json nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    BEGIN TRAN;
    IF NOT EXISTS (SELECT 1 FROM dbo.Products WITH (TABLOCKX, HOLDLOCK))
        EXEC dbo.usp_SeedProducts @Json;
    COMMIT;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_GetOrder @OrderId bigint
AS
BEGIN
    SET NOCOUNT ON;
    SELECT o.Id, o.CustomerRef, o.SubtotalCents, o.TaxCents, o.CreatedAt, b.Status, b.Attempts, b.LastError, b.ErpDocId
    FROM dbo.Orders o JOIN dbo.Outbox b ON b.OrderId = o.Id WHERE o.Id = @OrderId;
    SELECT OrderId, Sku, Qty, UnitPriceCents FROM dbo.OrderLines WHERE OrderId = @OrderId ORDER BY LineSeq;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Journals
AS
BEGIN
    SET NOCOUNT ON;
    SELECT j.DocId, j.ExternalRef, j.PostedAt, j.EntryType, l.Account, l.DebitCents, l.CreditCents
    FROM dbo.ErpJournal j JOIN dbo.ErpJournalLines l ON l.DocId = j.DocId
    ORDER BY j.DocId, l.LineSeq;
END
GO
-- Orders are read before journals: an order is marked Posted only after its journal exists,
-- so this order of reads cannot report a false "missing in ERP".
CREATE OR ALTER PROCEDURE dbo.usp_Snapshot @RecentOrders int
AS
BEGIN
    SET NOCOUNT ON;
    SELECT Sku, Name, PriceCents, Stock FROM dbo.Products ORDER BY Sku COLLATE Latin1_General_BIN2;

    SELECT o.Id, o.SubtotalCents + o.TaxCents, b.Status, o.CreatedAt
    FROM dbo.Orders o JOIN dbo.Outbox b ON b.OrderId = o.Id ORDER BY o.Id;

    DECLARE @recent TABLE (Id bigint NOT NULL PRIMARY KEY);
    INSERT @recent SELECT TOP (@RecentOrders) Id FROM dbo.Orders ORDER BY Id DESC;

    SELECT o.Id, o.CustomerRef, o.SubtotalCents, o.TaxCents, o.CreatedAt, b.Status, b.Attempts, b.LastError, b.ErpDocId
    FROM @recent r JOIN dbo.Orders o ON o.Id = r.Id JOIN dbo.Outbox b ON b.OrderId = o.Id ORDER BY o.Id DESC;
    SELECT l.OrderId, l.Sku, l.Qty, l.UnitPriceCents
    FROM @recent r JOIN dbo.OrderLines l ON l.OrderId = r.Id ORDER BY l.OrderId, l.LineSeq;

    EXEC dbo.usp_Journals;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_PlaceOrder
    @IdempotencyKey nvarchar(64), @CustomerRef nvarchar(40), @Now datetimeoffset(3), @LinesJson nvarchar(max), @OrderCap int
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    BEGIN TRAN;

    DECLARE @hash binary(32) = HASHBYTES('SHA2_256', CONCAT(@CustomerRef, N'|', @LinesJson));
    DECLARE @id bigint, @prior binary(32);
    -- Range lock on the key: concurrent requests with the same key queue here instead of both inserting.
    SELECT @id = Id, @prior = RequestHash FROM dbo.Orders WITH (UPDLOCK, HOLDLOCK) WHERE IdempotencyKey = @IdempotencyKey;
    IF @id IS NOT NULL
    BEGIN
        IF @prior IS NOT NULL AND @prior <> @hash
            THROW 50004, N'idempotency_key_reuse|This Idempotency-Key was already used with a different request', 1;
        COMMIT;
        SELECT @id AS OrderId, CAST(1 AS bit) AS Duplicate;
        EXEC dbo.usp_GetOrder @id;
        RETURN;
    END

    IF (SELECT COUNT(*) FROM dbo.Orders WITH (READPAST, READCOMMITTEDLOCK)) >= @OrderCap
        THROW 50008, N'demo_cap|Demo cap reached: press Reset demo data', 1;

    DECLARE @req TABLE (LineSeq int NOT NULL, Sku nvarchar(40) NOT NULL, Qty int NOT NULL);
    INSERT @req (LineSeq, Sku, Qty)
    SELECT CAST(j.[key] AS int) + 1, v.Sku, v.Qty
    FROM OPENJSON(@LinesJson) j CROSS APPLY OPENJSON(j.value) WITH (Sku nvarchar(40) '$.sku', Qty int '$.qty') v;

    IF NOT EXISTS (SELECT 1 FROM @req) OR EXISTS (SELECT 1 FROM @req WHERE Qty <= 0)
        THROW 50001, N'invalid_lines|An order needs at least one line with a positive quantity', 1;

    IF EXISTS (SELECT 1 FROM @req r LEFT JOIN dbo.Products p ON p.Sku = r.Sku WHERE p.Sku IS NULL)
        THROW 50002, N'unknown_sku|Unknown SKU', 1;

    DECLARE @need TABLE (Sku nvarchar(40) NOT NULL PRIMARY KEY, Qty int NOT NULL);
    INSERT @need SELECT Sku, SUM(Qty) FROM @req GROUP BY Sku;

    -- Check and decrement in one statement, so two orders cannot both take the last unit.
    UPDATE p SET Stock = p.Stock - n.Qty FROM dbo.Products p WITH (ROWLOCK) JOIN @need n ON n.Sku = p.Sku WHERE p.Stock >= n.Qty;
    IF @@ROWCOUNT <> (SELECT COUNT(*) FROM @need)
    BEGIN
        DECLARE @short nvarchar(40) = (SELECT TOP (1) p.Sku FROM @need n JOIN dbo.Products p ON p.Sku = n.Sku WHERE p.Stock < n.Qty ORDER BY p.Sku);
        DECLARE @msg nvarchar(200) = N'insufficient_stock|Not enough stock for ' + ISNULL(@short, N'an item');
        THROW 50003, @msg, 1;
    END

    DECLARE @sub bigint = (SELECT SUM(CAST(r.Qty AS bigint) * p.PriceCents) FROM @req r JOIN dbo.Products p ON p.Sku = r.Sku);
    -- 8.25% tax, integer half-up; must match OrderMath.Tax.
    DECLARE @tax bigint = (@sub * 825 + 5000) / 10000;

    INSERT dbo.Orders (IdempotencyKey, CustomerRef, SubtotalCents, TaxCents, CreatedAt, RequestHash) VALUES (@IdempotencyKey, @CustomerRef, @sub, @tax, @Now, @hash);
    SET @id = SCOPE_IDENTITY();

    INSERT dbo.OrderLines (OrderId, LineSeq, Sku, Qty, UnitPriceCents)
    SELECT @id, r.LineSeq, p.Sku, r.Qty, p.PriceCents FROM @req r JOIN dbo.Products p ON p.Sku = r.Sku;

    INSERT dbo.Outbox (OrderId, Status, Attempts, DueAt, UpdatedAt) VALUES (@id, 'Pending', 0, @Now, @Now);

    COMMIT;
    SELECT @id AS OrderId, CAST(0 AS bit) AS Duplicate;
    EXEC dbo.usp_GetOrder @id;
END
GO
-- UPDLOCK + READPAST lets parallel workers claim different rows without blocking; DueAt doubles as the lease expiry.
CREATE OR ALTER PROCEDURE dbo.usp_ClaimDue @Batch int, @Now datetimeoffset(3), @LockSeconds int
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    DECLARE @claimed TABLE (OrderId bigint NOT NULL PRIMARY KEY, Attempts int NOT NULL);
    ;WITH due AS (
        SELECT TOP (@Batch) OrderId, Status, DueAt, Attempts, UpdatedAt
        FROM dbo.Outbox WITH (UPDLOCK, READPAST, ROWLOCK)
        WHERE Status IN ('Pending','InFlight') AND DueAt <= @Now
        ORDER BY DueAt, OrderId
    )
    UPDATE due SET Status = 'InFlight', DueAt = DATEADD(SECOND, @LockSeconds, @Now), UpdatedAt = @Now
    OUTPUT inserted.OrderId, inserted.Attempts INTO @claimed (OrderId, Attempts);

    SELECT o.Id, o.SubtotalCents, o.TaxCents, c.Attempts
    FROM @claimed c JOIN dbo.Orders o ON o.Id = c.OrderId
    ORDER BY o.Id;

    SELECT MIN(DueAt) AS NextDueAt FROM dbo.Outbox WITH (READPAST, READCOMMITTEDLOCK)
    WHERE Status IN ('Pending','InFlight') AND OrderId NOT IN (SELECT OrderId FROM @claimed);
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_MarkPosted @OrderId bigint, @ErpDocId varchar(20), @Now datetimeoffset(3)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE dbo.Outbox SET Status = 'Posted', ErpDocId = @ErpDocId, LastError = NULL, UpdatedAt = @Now
    WHERE OrderId = @OrderId AND Status IN ('InFlight','Pending');
END
GO
-- @AttemptsSoFar makes a retried or late call a no-op.
CREATE OR ALTER PROCEDURE dbo.usp_MarkFailed @OrderId bigint, @AttemptsSoFar int, @Error nvarchar(max), @NextAttemptAt datetimeoffset(3), @MaxAttempts int, @Now datetimeoffset(3)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE dbo.Outbox
    SET Attempts = Attempts + 1,
        LastError = LEFT(@Error, 400),
        Status = CASE WHEN Attempts + 1 >= @MaxAttempts THEN 'DeadLetter' ELSE 'Pending' END,
        DueAt = @NextAttemptAt,
        UpdatedAt = @Now
    WHERE OrderId = @OrderId AND Status IN ('InFlight','Pending') AND Attempts = @AttemptsSoFar;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Requeue @OrderId bigint, @Now datetimeoffset(3)
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE dbo.Outbox SET Status = 'Pending', Attempts = 0, DueAt = @Now, ErpDocId = NULL, UpdatedAt = @Now
    WHERE OrderId = @OrderId;
    SELECT @@ROWCOUNT AS Requeued;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_PostJournal @ExternalRef varchar(40), @SubtotalCents bigint, @TaxCents bigint, @Now datetimeoffset(3)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    IF @SubtotalCents < 0 OR @TaxCents < 0
        THROW 50005, N'invalid_amount|Journal amounts must not be negative', 1;
    BEGIN TRAN;
    DECLARE @doc varchar(20) = (SELECT DocId FROM dbo.ErpJournal WITH (UPDLOCK, HOLDLOCK) WHERE ExternalRef = @ExternalRef AND EntryType = 'Sale');
    IF @doc IS NOT NULL
    BEGIN
        COMMIT;
        SELECT @doc AS DocId, CAST(1 AS bit) AS Duplicate;
        RETURN;
    END
    DECLARE @n int = NEXT VALUE FOR dbo.JournalSeq;
    SET @doc = 'JE-' + CASE WHEN @n < 1000000 THEN RIGHT('000000' + CAST(@n AS varchar(10)), 6) ELSE CAST(@n AS varchar(10)) END;
    INSERT dbo.ErpJournal (DocId, ExternalRef, PostedAt, EntryType) VALUES (@doc, @ExternalRef, @Now, 'Sale');
    INSERT dbo.ErpJournalLines (DocId, LineSeq, Account, DebitCents, CreditCents) VALUES
        (@doc, 1, '1200', @SubtotalCents + @TaxCents, 0),
        (@doc, 2, '4000', 0, @SubtotalCents),
        (@doc, 3, '2200', 0, @TaxCents);
    COMMIT;
    SELECT @doc AS DocId, CAST(0 AS bit) AS Duplicate;
END
GO
-- Corrects a posting without editing it: books the difference between what the ledger holds and what it should hold.
CREATE OR ALTER PROCEDURE dbo.usp_PostAdjustment @ExternalRef varchar(40), @SubtotalCents bigint, @TaxCents bigint, @Now datetimeoffset(3)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    IF @SubtotalCents < 0 OR @TaxCents < 0
        THROW 50005, N'invalid_amount|Journal amounts must not be negative', 1;
    BEGIN TRAN;
    IF NOT EXISTS (SELECT 1 FROM dbo.ErpJournal WITH (UPDLOCK, HOLDLOCK) WHERE ExternalRef = @ExternalRef)
    BEGIN
        COMMIT;
        SELECT CAST(NULL AS varchar(20)) AS DocId;
        RETURN;
    END
    DECLARE @delta TABLE (LineSeq int NOT NULL, Account varchar(8) NOT NULL, Cents bigint NOT NULL);
    INSERT @delta (LineSeq, Account, Cents)
    SELECT w.LineSeq, w.Account, w.Cents - ISNULL((
        SELECT SUM(l.DebitCents - l.CreditCents)
        FROM dbo.ErpJournal j JOIN dbo.ErpJournalLines l ON l.DocId = j.DocId
        WHERE j.ExternalRef = @ExternalRef AND l.Account = w.Account), 0)
    FROM (VALUES (1, '1200', @SubtotalCents + @TaxCents), (2, '4000', -@SubtotalCents), (3, '2200', -@TaxCents)) w (LineSeq, Account, Cents);

    DELETE FROM @delta WHERE Cents = 0;
    DECLARE @doc varchar(20);
    IF EXISTS (SELECT 1 FROM @delta)
    BEGIN
        DECLARE @n int = NEXT VALUE FOR dbo.JournalSeq;
        SET @doc = 'JE-' + CASE WHEN @n < 1000000 THEN RIGHT('000000' + CAST(@n AS varchar(10)), 6) ELSE CAST(@n AS varchar(10)) END;
        INSERT dbo.ErpJournal (DocId, ExternalRef, PostedAt, EntryType) VALUES (@doc, @ExternalRef, @Now, 'Adjustment');
        INSERT dbo.ErpJournalLines (DocId, LineSeq, Account, DebitCents, CreditCents)
        SELECT @doc, ROW_NUMBER() OVER (ORDER BY LineSeq), Account,
               CASE WHEN Cents > 0 THEN Cents ELSE 0 END, CASE WHEN Cents < 0 THEN -Cents ELSE 0 END
        FROM @delta;
    END
    COMMIT;
    SELECT @doc AS DocId;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_DemoRemoveJournals @ExternalRef varchar(40)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    EXEC sys.sp_set_session_context N'ledger_maintenance', 1;
    BEGIN TRAN;
    DELETE l FROM dbo.ErpJournalLines l JOIN dbo.ErpJournal j ON j.DocId = l.DocId WHERE j.ExternalRef = @ExternalRef;
    DELETE FROM dbo.ErpJournal WHERE ExternalRef = @ExternalRef;
    COMMIT;
    EXEC sys.sp_set_session_context N'ledger_maintenance', 0;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_DemoTamperJournal @ExternalRef varchar(40), @DeltaCents bigint
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    EXEC sys.sp_set_session_context N'ledger_maintenance', 1;
    UPDATE l SET DebitCents = CASE WHEN l.Account = '1200' THEN l.DebitCents + @DeltaCents ELSE l.DebitCents END,
                 CreditCents = CASE WHEN l.Account = '4000' THEN l.CreditCents + @DeltaCents ELSE l.CreditCents END
    FROM dbo.ErpJournalLines l JOIN dbo.ErpJournal j ON j.DocId = l.DocId
    WHERE j.ExternalRef = @ExternalRef AND j.EntryType = 'Sale';
    EXEC sys.sp_set_session_context N'ledger_maintenance', 0;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_Reset @CatalogJson nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON; SET XACT_ABORT ON;
    EXEC sys.sp_set_session_context N'ledger_maintenance', 1;
    BEGIN TRAN;
    DELETE FROM dbo.ErpJournalLines;
    DELETE FROM dbo.ErpJournal;
    DELETE FROM dbo.Outbox;
    DELETE FROM dbo.OrderLines;
    DELETE FROM dbo.Orders;
    -- RESEED 0 on a table that has never held a row would make the next id 0.
    IF EXISTS (SELECT 1 FROM sys.identity_columns WHERE object_id = OBJECT_ID('dbo.Orders') AND last_value IS NOT NULL)
        DBCC CHECKIDENT ('dbo.Orders', RESEED, 0) WITH NO_INFOMSGS;
    ALTER SEQUENCE dbo.JournalSeq RESTART WITH 1;
    EXEC dbo.usp_SeedProducts @CatalogJson;
    COMMIT;
    EXEC sys.sp_set_session_context N'ledger_maintenance', 0;
END
GO
