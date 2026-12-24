-- Every history that could be used to split, by basis. 'recorded' is what the other two ERPs shipped line by line.
CREATE TABLE mix AS
WITH own AS (
  SELECT customer, family, sku, item, units, usd_cents FROM silver_history WHERE customer IS NOT NULL
), pairs AS (
  SELECT c.key AS customer, c.channel, f.family FROM customer c CROSS JOIN (SELECT DISTINCT family FROM family) f
)
SELECT 'own' AS basis, customer, family, sku, item, units, usd_cents FROM own
UNION ALL
SELECT 'channel', p.customer, p.family, h.sku, h.item, h.units, h.usd_cents
FROM pairs p JOIN silver_history h ON h.family = p.family AND h.channel = p.channel
UNION ALL
SELECT 'all', p.customer, p.family, h.sku, h.item, h.units, h.usd_cents
FROM pairs p JOIN silver_history h ON h.family = p.family
UNION ALL
SELECT 'recorded', customer, family, sku, item, CAST(greatest(units, 0) AS BIGINT), CAST(greatest(usd_cents, 0) AS BIGINT)
FROM silver_recorded WHERE reason IS NULL;

CREATE TABLE silver_summary AS
WITH s AS (
  SELECT b.line_no, b.customer AS source_customer, c.key AS customer, f.family, b.fiscal,
         b.qty AS src_qty, b.amount AS src_amount, to_usd(b.amount, fx.rate_e4) AS usd_cents
  FROM bronze_line b
  JOIN family f ON f.code = b.family_code
  JOIN fx ON fx.currency = b.currency
  LEFT JOIN customer_crosswalk c ON c.source = 'jde' AND c.customer = b.customer
  WHERE b.source = 'jde'
), based AS (
  SELECT s.*, CASE WHEN EXISTS (SELECT 1 FROM mix m WHERE m.basis = 'own' AND m.customer = s.customer AND m.family = s.family)
                   THEN 'own' ELSE d.basis END AS basis
  FROM s LEFT JOIN mix_basis d ON d.customer = s.customer AND d.family = s.family
), facts AS (
  SELECT b.line_no, coalesce(sum(m.units) FILTER (m.sku IS NOT NULL), 0) AS usable,
         min(m.item) FILTER (m.sku IS NULL) AS unmapped_item
  FROM based b LEFT JOIN mix m ON m.basis = b.basis AND m.customer = b.customer AND m.family = b.family
  GROUP BY b.line_no
)
SELECT b.*, f.unmapped_item,
       CASE WHEN b.customer IS NULL THEN 'customer'
            WHEN f.unmapped_item IS NOT NULL THEN 'mix_item'
            WHEN f.usable = 0 THEN 'mix'
       END AS reason
FROM based b JOIN facts f USING (line_no);

-- Largest remainder in whole numbers: give everyone the rounded-down share, then hand the left-over
-- eaches (or cents) one by one to the largest remainders. Ties go to the first SKU, so a rerun gives the same answer.
CREATE TABLE gold_split AS
WITH days AS (
  SELECT fiscal, period, count(*) AS n FROM calendar WHERE workday AND fiscal IS NOT NULL GROUP BY fiscal, period
), weights AS (
  SELECT s.line_no, s.customer, s.basis, s.src_qty, s.src_amount, s.usd_cents, m.sku, d.period, d.n AS workdays,
         CAST(sum(m.units) AS HUGEINT) AS mix_units, CAST(sum(m.usd_cents) AS HUGEINT) AS mix_cents
  FROM silver_summary s
  JOIN mix m ON m.basis = s.basis AND m.customer = s.customer AND m.family = s.family
  JOIN days d ON d.fiscal = s.fiscal
  WHERE s.reason IS NULL
  GROUP BY ALL
), shared AS (
  SELECT *, mix_units * workdays AS wq,
         CASE WHEN sum(mix_cents) OVER l > 0 THEN mix_cents ELSE mix_units END * workdays AS wa
  FROM weights WINDOW l AS (PARTITION BY line_no)
), totals AS (
  SELECT *, sum(wq) OVER l AS tq, sum(wa) OVER l AS ta FROM shared WINDOW l AS (PARTITION BY line_no)
), floors AS (
  SELECT *, abs(src_qty) * wq // tq AS fq, abs(src_qty) * wq % tq AS rq,
         abs(usd_cents) * wa // ta AS fa, abs(usd_cents) * wa % ta AS ra
  FROM totals
), ranked AS (
  SELECT *, row_number() OVER (PARTITION BY line_no ORDER BY rq DESC, sku, period) AS kq,
         row_number() OVER (PARTITION BY line_no ORDER BY ra DESC, sku, period) AS ka,
         abs(src_qty) - sum(fq) OVER l AS left_q, abs(usd_cents) - sum(fa) OVER l AS left_a
  FROM floors WINDOW l AS (PARTITION BY line_no)
)
SELECT line_no, customer, basis, sku, period, workdays, src_qty, usd_cents AS line_cents,
       CAST(mix_units AS BIGINT) AS mix_units, CAST(mix_cents AS BIGINT) AS mix_cents,
       CAST(wq AS DOUBLE) / CAST(tq AS DOUBLE) AS share_units, CAST(wa AS DOUBLE) / CAST(ta AS DOUBLE) AS share_cents,
       kq <= left_q AS extra_unit, ka <= left_a AS extra_cent,
       CAST(sign(src_qty) * (fq + CASE WHEN kq <= left_q THEN 1 ELSE 0 END) AS BIGINT) AS units,
       CAST(sign(usd_cents) * (fa + CASE WHEN ka <= left_a THEN 1 ELSE 0 END) AS BIGINT) AS usd_cents
FROM ranked;

-- Each gold row keeps the source line it came from, in the source's own unit and currency.
CREATE TABLE gold_line AS
SELECT s.source, s.line_no, s.sku, s.customer, c.period, s.units, s.usd_cents,
       s.src_qty, s.src_amount, FALSE AS is_split
FROM silver_recorded s JOIN calendar c ON c.day = s.ship_date WHERE s.reason IS NULL
UNION ALL
SELECT 'jde', line_no, sku, customer, period, units, usd_cents, units, usd_cents, TRUE FROM gold_split
WHERE units <> 0 OR usd_cents <> 0;

CREATE TABLE held AS
SELECT source, line_no, reason, item, unit, source_customer, customer, family, src_qty, src_amount, usd_cents
FROM silver_recorded WHERE reason IS NOT NULL
UNION ALL
SELECT 'jde', line_no, reason, unmapped_item, 'EA', source_customer, customer, family, src_qty, src_amount, usd_cents
FROM silver_summary WHERE reason IS NOT NULL;
