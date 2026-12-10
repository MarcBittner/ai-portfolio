CREATE OR ALTER PROCEDURE dbo.usp_RankAccounts @floor float
AS
BEGIN
    SET NOCOUNT ON;
    WITH Lift AS (
        SELECT Play,
               CAST(MailedMeetings AS float) / NULLIF(Mailed, 0) - CAST(HeldMeetings AS float) / NULLIF(Held, 0) AS Raw
        FROM dbo.PlayHistory
    ),
    Floored AS (
        SELECT Play, CASE WHEN ISNULL(Raw, 0) > @floor THEN Raw ELSE @floor END AS Lift FROM Lift
    )
    SELECT a.Id, a.Company, a.FirstName, a.Role, a.Rep, a.AnnualValue, a.Play, a.Fact, a.DaysSinceTouch, a.DaysSinceLetter,
           a.OptedOut, a.AddressVerified, a.OpenComplaint,
           f.Lift,
           CAST(ROUND(CAST(a.AnnualValue AS float) * f.Lift, 0) AS decimal(12,0)) AS ExpectedAdded
    FROM dbo.Accounts AS a
    JOIN Floored AS f ON f.Play = a.Play
    WHERE a.OptedOut = 0 AND a.AddressVerified = 1 AND a.OpenComplaint = 0
      AND (a.DaysSinceLetter IS NULL OR a.DaysSinceLetter >= 45)
      AND a.DaysSinceTouch >= 5
    ORDER BY ExpectedAdded DESC, a.Id;
END
GO
CREATE OR ALTER PROCEDURE dbo.usp_BlockedAccounts
AS
BEGIN
    SET NOCOUNT ON;
    SELECT a.Id, a.Company, a.FirstName, a.Role, a.Rep, a.AnnualValue, a.Play, a.Fact, a.DaysSinceTouch, a.DaysSinceLetter,
           a.OptedOut, a.AddressVerified, a.OpenComplaint, r.Reason
    FROM dbo.Accounts AS a
    CROSS APPLY (SELECT CASE
        WHEN a.OptedOut = 1 THEN N'Asked not to be contacted'
        WHEN a.OpenComplaint = 1 THEN N'Open complaint: customer service goes first'
        WHEN a.AddressVerified = 0 THEN N'Mailing address not verified'
        WHEN a.DaysSinceLetter < 45 THEN N'Got a letter in the last 45 days'
        WHEN a.DaysSinceTouch < 5 THEN N'A rep spoke with them this week'
    END AS Reason) AS r
    WHERE r.Reason IS NOT NULL
    ORDER BY a.Id;
END
