CREATE OR ALTER PROCEDURE dbo.usp_RefreshExpectedOutcomes
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    BEGIN TRANSACTION;
        DELETE dbo.ExpectedOutcome;
        INSERT dbo.ExpectedOutcome (ClaimId, Reduction, Net, Recovery, Paid)
        SELECT ClaimId, Reduction, Net, Recovery, Paid FROM dbo.fn_ClaimOutcome();
    COMMIT;
END;
GO

-- @Rows is the "rows" array the web API returns from /api/parity.
CREATE OR ALTER PROCEDURE dbo.usp_RunParity
    @Rows nvarchar(max)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF ISJSON(@Rows) <> 1 THROW 50001, 'Rows must be a JSON array.', 1;

    DECLARE @RunId int;
    BEGIN TRANSACTION;
        INSERT dbo.ParityRun (Claims, Mismatches) VALUES (0, 0);
        SET @RunId = SCOPE_IDENTITY();

        -- A claim the port did not return counts as a mismatch.
        INSERT dbo.ParityResult (RunId, ClaimId, ExpectedPaid, PortedPaid, IsMatch)
        SELECT @RunId, e.ClaimId, e.Paid, j.Paid, CASE WHEN j.Paid = e.Paid THEN 1 ELSE 0 END
        FROM dbo.fn_ClaimOutcome() AS e
        LEFT JOIN OPENJSON(@Rows)
             WITH (ClaimId varchar(10) '$.claim.id', Paid decimal(12,2) '$.ported.pay') AS j
             ON j.ClaimId = e.ClaimId;

        UPDATE dbo.ParityRun
        SET Claims     = (SELECT COUNT(*) FROM dbo.ParityResult WHERE RunId = @RunId),
            Mismatches = (SELECT COUNT(*) FROM dbo.ParityResult WHERE RunId = @RunId AND IsMatch = 0)
        WHERE RunId = @RunId;
    COMMIT;

    SELECT ClaimId, ExpectedPaid, PortedPaid
    FROM dbo.ParityResult
    WHERE RunId = @RunId AND IsMatch = 0
    ORDER BY ClaimId;
END;
