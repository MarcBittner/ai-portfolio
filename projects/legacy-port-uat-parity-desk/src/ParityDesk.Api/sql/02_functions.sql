CREATE OR ALTER FUNCTION dbo.fn_ClaimOutcome()
RETURNS TABLE
AS RETURN
    WITH p AS
    (
        SELECT MAX(CASE WHEN Name = 'rate_per_week' THEN Value END)              AS Rate,
               CAST(MAX(CASE WHEN Name = 'max_weeks' THEN Value END) AS int)     AS MaxWeeks,
               MAX(CASE WHEN Name = 'recoup_cap' THEN Value END)                 AS RecoupCap
        FROM dbo.RuleParameter
    )
    SELECT c.ClaimId,
           r.Reduction,
           n.Net,
           v.Recovery,
           CAST(n.Net - v.Recovery AS decimal(12,2)) AS Paid
    FROM dbo.Claim AS c
    CROSS JOIN p
    -- R1: half cents round up (T-SQL ROUND). R2: a waiver has no week limit.
    CROSS APPLY (SELECT CAST(CASE WHEN c.Waiver = 1 THEN 0
                             ELSE ROUND(c.Monthly * p.Rate *
                                        CASE WHEN c.WeeksLate < p.MaxWeeks THEN c.WeeksLate ELSE p.MaxWeeks END, 2)
                             END AS decimal(12,2)) AS Reduction) AS r
    CROSS APPLY (SELECT CAST(c.Monthly - r.Reduction AS decimal(12,2)) AS Net) AS n
    -- R3: the recovery cap is taken on the net benefit, not the gross.
    CROSS APPLY (SELECT CAST(ROUND(n.Net * p.RecoupCap, 2) AS decimal(12,2)) AS Cap) AS k
    CROSS APPLY (SELECT CASE WHEN c.PriorOverpayment < k.Cap THEN c.PriorOverpayment ELSE k.Cap END AS Recovery) AS v;
