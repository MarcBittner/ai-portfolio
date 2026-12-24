-- The proof: the sender's control total against what is really in gold, what is held and what was left out.
-- Gold is summed from gold itself, so a join that doubles or drops a line shows up as a difference.
CREATE TABLE tieout AS
WITH g AS (
  SELECT source, sum(src_qty) q, sum(src_amount) a, sum(usd_cents) usd, sum(units) units,
         sum(units) FILTER (is_split) split_units
  FROM gold_line GROUP BY source
), h AS (
  SELECT source, sum(src_qty) FILTER (reason <> 'left_out') q, sum(src_amount) FILTER (reason <> 'left_out') a,
         sum(usd_cents) FILTER (reason <> 'left_out') usd,
         sum(src_qty) FILTER (reason = 'left_out') lq, sum(src_amount) FILTER (reason = 'left_out') la,
         sum(usd_cents) FILTER (reason = 'left_out') lusd
  FROM held GROUP BY source
), v AS (
  SELECT c.*, fx.rate_e4,
         coalesce(g.q, 0) gq, coalesce(g.a, 0) ga, coalesce(g.usd, 0) gusd, coalesce(g.units, 0) gunits,
         coalesce(g.split_units, 0) sunits,
         coalesce(h.q, 0) hq, coalesce(h.a, 0) ha, coalesce(h.usd, 0) husd,
         coalesce(h.lq, 0) lq, coalesce(h.la, 0) la, coalesce(h.lusd, 0) lusd
  FROM bronze_control c JOIN fx USING (currency) LEFT JOIN g USING (source) LEFT JOIN h USING (source)
  WHERE c.source <> 'jde_mix'
)
SELECT source, file, currency, rate_e4,
       CAST(row_count AS BIGINT) AS control_rows, CAST(qty AS BIGINT) AS control_qty, CAST(amount AS BIGINT) AS control_amount,
       to_usd(amount, rate_e4) AS control_usd,
       CAST(gq AS BIGINT) AS gold_qty, CAST(ga AS BIGINT) AS gold_amount,
       CAST(hq AS BIGINT) AS held_qty, CAST(ha AS BIGINT) AS held_amount,
       CAST(lq AS BIGINT) AS left_qty, CAST(la AS BIGINT) AS left_amount,
       CAST(gq + hq + lq - qty AS BIGINT) AS diff_qty, CAST(ga + ha + la - amount AS BIGINT) AS diff_amount,
       CAST(gunits AS BIGINT) AS gold_units, CAST(sunits AS BIGINT) AS split_units,
       CAST(gusd AS BIGINT) AS gold_usd, CAST(husd AS BIGINT) AS held_usd, CAST(lusd AS BIGINT) AS left_usd,
       CAST(gusd + husd + lusd - to_usd(ga + ha + la, rate_e4) AS BIGINT) AS fx_rounding
FROM v ORDER BY source;
