-- A firm buys up to eight weeks of use. Joined: pieces one firm has to spare beyond its own eight weeks
-- cover what another firm would have bought. The saving is those pieces at the price of the line that
-- would have bought them, so a price difference between firms never counts as a saving.
-- "members" says which lines are one product; a "scenario" is one way of answering the open questions.
WITH piece AS (
    SELECT m.scenario, m.product, m.line, l.price_cents, m.size,
           l.on_shelf * m.size                  AS shelf,
           (l.used * m.size * 8 + 12) / 13      AS need      -- eight of 13 weeks, rounded up
    FROM members m JOIN lines l ON l.line = m.line
    WHERE m.size IS NOT NULL
), gap AS (
    SELECT *, MAX(need - shelf, 0) AS missing, MAX(shelf - need, 0) AS spare FROM piece
), queue AS (
    SELECT *,
           SUM(spare) OVER (PARTITION BY scenario, product) AS pool,
           COALESCE(SUM(missing) OVER (PARTITION BY scenario, product
                    ORDER BY 1.0 * price_cents / size DESC, line
                    ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS taken   -- dearest first
    FROM gap
)
SELECT scenario, product, line, shelf, need, missing, spare, price_cents, size,
       MAX(MIN(missing, pool - taken), 0) AS covered,
       CAST(ROUND(1.0 * MAX(MIN(missing, pool - taken), 0) * price_cents / size) AS INTEGER) AS saved_cents,
       CAST(ROUND(1.0 * missing * price_cents / size) AS INTEGER) AS bought_cents
FROM queue;
