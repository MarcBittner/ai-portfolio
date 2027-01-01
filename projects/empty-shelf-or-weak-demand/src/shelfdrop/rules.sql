-- The business rules, each once: a name, a sentence in plain words and the SQL that runs.
-- The page shows these same statements. "periods" holds the four weeks being compared and the
-- weeks counted as normal for each; "w" tells one set of files from another.

-- rule: refunds_to_come | Recent video shop orders are not final | Refunds keep arriving for weeks. From orders more than 60 days old we know what share still comes back after a given number of days, and take that share off recent days.
CREATE TABLE refunds_to_come AS
WITH old AS (
  SELECT w, sum(units - canceled_units) AS kept FROM video_orders
  WHERE order_day <= getvariable('pulled') - 60 GROUP BY w
), lags AS (
  SELECT w, refund_day - order_day AS lag, sum(units) AS units FROM video_refunds
  WHERE order_day <= getvariable('pulled') - 60 GROUP BY ALL
), ages AS (
  SELECT DISTINCT w, getvariable('pulled') - order_day AS age FROM video_orders
)
SELECT a.w, a.age, coalesce(sum(l.units), 0) / any_value(o.kept) AS share_still_to_come
FROM ages a JOIN old o USING (w) LEFT JOIN lags l ON l.w = a.w AND l.lag > a.age
GROUP BY a.w, a.age;

-- rule: kept_orders | A video shop sale is an order that stayed | Canceled and refunded orders are taken out by the day of the ORDER, not the day of the refund.
CREATE TABLE video_kept AS
WITH back AS (
  SELECT w, order_day, sku, sum(units) AS units, sum(usd) AS usd FROM video_refunds GROUP BY ALL
), seen AS (
  SELECT o.w, o.order_day AS d, o.sku,
         o.units - o.canceled_units - coalesce(b.units, 0) AS units,
         o.gmv_usd - o.canceled_usd - coalesce(b.usd, 0) AS usd,
         (o.units - o.canceled_units) * coalesce(t.share_still_to_come, 0) AS units_to_come,
         o.gmv_usd / nullif(o.units, 0) AS price
  FROM video_orders o
  LEFT JOIN back b USING (w, order_day, sku)
  LEFT JOIN refunds_to_come t ON t.w = o.w AND t.age = getvariable('pulled') - o.order_day
)
SELECT w, d, sku, units - units_to_come AS units, usd - units_to_come * coalesce(price, 0) AS usd,
       units_to_come * coalesce(price, 0) AS usd_to_come, d > getvariable('pulled') - 41 AS not_final
FROM seen;

-- rule: shoppers_price | One sale, one price: what the shopper paid | The online store also reports the lower price it pays the brand (shippedCogs). All three stores are counted at the shopper's price (the online store's orderedRevenue), never mixed.
CREATE TABLE sales AS
SELECT w, 'online' AS s, sku, startDate AS d, orderedUnits::DOUBLE AS units, orderedRevenue AS revenue
FROM online_sales
UNION ALL SELECT w, 'chain', sku, day, units, sales_usd FROM chain_daily
UNION ALL SELECT w, 'video', sku, d, units, usd FROM video_kept;

-- rule: what_was_on_the_shelf | A day when shoppers could not buy | Stock that is reserved cannot be sold. No sellable stock and no sales is an empty day; sales and no stock left is sold out during the day; in the chain, fewer than 95 of 100 stores having it is a part-empty shelf. No stock file means unknown.
CREATE TABLE day AS
WITH shelf AS (
  SELECT w, 'online' AS s, sku, startDate AS d,
         CASE WHEN sellableOnHandInventoryUnits > 0 THEN 1.0 ELSE 0.0 END AS share
  FROM online_stock
  UNION ALL SELECT w, 'chain', sku, day, stores_with_stock / stores_total FROM chain_daily
  UNION ALL SELECT w, 'video', sku, day, CASE WHEN on_hand - reserved > 0 THEN 1.0 ELSE 0.0 END FROM video_stock
), joined AS (
  SELECT c.w, c.s, c.sku, p.family, c.d, coalesce(x.units, 0) AS units, coalesce(x.revenue, 0) AS revenue,
         c.regular_price, c.paid_price, c.promo, h.share,
         CASE WHEN h.share IS NULL THEN 'unknown'
              WHEN h.share >= 0.95 THEN 'full'
              WHEN c.s = 'chain' AND h.share > 0 THEN 'partial'
              WHEN coalesce(x.units, 0) > 0 THEN 'soldout'
              ELSE 'empty' END AS state
  FROM calendar c
  JOIN products p USING (w, sku)
  LEFT JOIN sales x USING (w, s, sku, d)
  LEFT JOIN shelf h USING (w, s, sku, d)
)
SELECT *, state IN ('empty', 'soldout', 'partial') AS short FROM joined;

-- rule: as_reports_add_up | How the drop looks when the three files are simply added | The online store at the price it pays the brand, the chain's weeks ending on Friday, the video shop with canceled and refunded orders still in.
CREATE TABLE as_reported AS
WITH plain AS (
  SELECT w, 'online' AS s, startDate AS d, shippedCogs AS usd, 0 AS days_early FROM online_sales
  UNION ALL SELECT w, 'chain', day, sales_usd, 1 FROM chain_daily
  UNION ALL SELECT w, 'video', order_day, gmv_usd, 0 FROM video_orders
)
SELECT p.w, p.s, r.period, sum(p.usd) AS usd
FROM plain p
JOIN report_periods r ON p.d BETWEEN r.start - p.days_early AND r.start + 27 - p.days_early
GROUP BY ALL;

-- rule: promotion_lift | What a promotion usually adds | Units on past promotion days with stock, divided by units on other days with stock, for the same product and store.
CREATE TABLE lift AS
WITH h AS (
  SELECT w, s, sku,
         avg(units) FILTER (WHERE promo) AS on_promo, count(*) FILTER (WHERE promo) AS n,
         avg(units) FILTER (WHERE NOT promo) AS off_promo
  FROM day WHERE d < getvariable('history_end') AND NOT short GROUP BY ALL
), pooled AS (
  SELECT median(on_promo / off_promo) AS lift FROM h WHERE n >= 5 AND off_promo > 0
)
SELECT w, s, sku,
       coalesce(CASE WHEN n >= 5 AND off_promo > 0 THEN on_promo / off_promo END, pooled.lift, 1.0) AS lift
FROM h, pooled;

-- rule: price_response | How units answer the regular price | One slope for all products: log units against log regular price on past days with stock and without promotion.
CREATE TABLE price_response AS
WITH h AS (
  SELECT ln(units + 0.5) - avg(ln(units + 0.5)) OVER (PARTITION BY w, s, sku) AS y,
         ln(regular_price) - avg(ln(regular_price)) OVER (PARTITION BY w, s, sku) AS x
  FROM day WHERE d < getvariable('history_end') AND NOT short AND NOT promo
)
SELECT greatest(-4.0, least(0.0, coalesce(regr_slope(y, x), 0))) AS slope FROM h;

-- rule: normal_week | What a normal week is (your choice) | Units per weekday and the regular price in the weeks you chose. "The last eight weeks" keeps every day. The other two choices, last year included, drop promotion days and empty days first.
CREATE TABLE normal AS
WITH picked AS (
  SELECT p.period, d.w, d.s, d.sku, isodow(d.d) AS dow, d.units, d.regular_price,
         NOT getvariable('clean_only') OR (NOT d.promo AND NOT d.short) AS counts
  FROM periods p JOIN day d
    ON d.w = p.w AND (p.sku IS NULL OR (d.sku = p.sku AND d.s = p.s)) AND d.d BETWEEN p.normal_from AND p.normal_to
), whole AS (
  SELECT period, w, s, sku, count(*) AS days_on_record, count(*) FILTER (WHERE counts) AS days_used,
         avg(units) FILTER (WHERE counts) AS units, avg(regular_price) FILTER (WHERE counts) AS price
  FROM picked GROUP BY ALL
), by_day AS (
  SELECT period, w, s, sku, dow, avg(units) AS units FROM picked WHERE counts GROUP BY ALL HAVING count(*) >= 2
)
SELECT whole.period, whole.w, whole.s, whole.sku, k.dow, coalesce(b.units, whole.units) AS base,
       whole.price, whole.days_on_record, whole.days_used
FROM whole CROSS JOIN range(1, 8) AS k(dow)
LEFT JOIN by_day b ON b.period = whole.period AND b.w = whole.w AND b.s = whole.s AND b.sku = whole.sku AND b.dow = k.dow;

-- rule: same_four_weeks | One meaning of a week | Compare day by day, then build the same four weeks, Sunday to Saturday, for all three stores. Each day gets the units expected from a normal day of that weekday, at that day's promotion and price.
CREATE TABLE expected AS
SELECT p.period, d.w, d.s, d.sku, d.family, d.d, d.d - p.start AS i, d.units, d.revenue, d.state, d.share,
       d.promo, d.short, d.paid_price, d.regular_price, n.base,
       CASE WHEN d.promo THEN l.lift ELSE 1.0 END AS promo_units,
       d.paid_price / d.regular_price AS deal,
       power(d.regular_price / n.price, r.slope) AS price_units,
       h.d IS NOT NULL AS hidden,
       coalesce(max(d.short::INT) OVER (PARTITION BY p.period, d.w, d.s, d.sku ORDER BY d.d
                ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING), 0) = 1 AS just_after_short,
       sum(d.short::INT) OVER (PARTITION BY p.period, d.w, d.s, d.family, d.d) > d.short::INT AS other_size_short
FROM periods p
JOIN day d ON d.w = p.w AND (p.sku IS NULL OR (d.sku = p.sku AND d.s = p.s)) AND d.d BETWEEN p.start AND p.start + 27
JOIN normal n ON n.period = p.period AND n.w = d.w AND n.s = d.s AND n.sku = d.sku AND n.dow = isodow(d.d)
JOIN lift l ON l.w = d.w AND l.s = d.s AND l.sku = d.sku
CROSS JOIN price_response r
LEFT JOIN hidden h ON h.period = p.period AND h.d = d.d;

-- rule: demand_level | What shoppers wanted, measured only on ordinary days | Sales on days with stock, divided by what normal days would give. Days just after an empty shelf, and days when the other size is missing, are left out.
CREATE TABLE demand_level AS
SELECT period, w, s, sku,
       count(*) FILTER (WHERE ordinary) AS ordinary_days,
       sum(units) FILTER (WHERE ordinary) / nullif(sum(base * promo_units * price_units) FILTER (WHERE ordinary), 0) AS level,
       count(*) FILTER (WHERE promo) AS promo_days, count(*) FILTER (WHERE short) AS short_days,
       count(*) FILTER (WHERE promo AND short) AS both_days, count(*) FILTER (WHERE state = 'unknown') AS unknown_days
FROM (SELECT *, NOT short AND NOT hidden AND NOT just_after_short AND NOT other_size_short AS ordinary FROM expected)
GROUP BY ALL;

-- rule: could_not_be_bought | Sales that an empty shelf hid | On a short day: units sold on a day like it in your normal weeks (weekday, promotion, price) less what could be served. Then take back what was not lost: shoppers who took the other size that day, and those who bought within five days of the shelf being filled.
CREATE TABLE lost AS
WITH x AS (
  SELECT e.*, e.base * e.promo_units * e.price_units AS normal_units,
         e.base * e.promo_units * e.price_units * k.level AS now_units
  FROM expected e JOIN demand_level k USING (period, w, s, sku)
), missed AS (
  SELECT *, CASE state WHEN 'empty' THEN normal_units
                       WHEN 'soldout' THEN greatest(0, normal_units - units)
                       WHEN 'partial' THEN normal_units * (1 - share)
                       ELSE 0 END AS missing
  FROM x
), totals AS (
  SELECT period, w, s, sku, family, sum(missing) AS units_missing, sum(missing * paid_price) AS usd_missing,
         avg(paid_price) AS price
  FROM missed GROUP BY ALL
), came_back AS (
  SELECT period, w, s, sku, sum(units - now_units) AS extra
  FROM x WHERE just_after_short AND NOT short GROUP BY ALL
), other AS (
  SELECT a.period, a.w, a.s, a.sku, sum(b.units - b.now_units) AS extra, avg(b.paid_price) AS price
  FROM x a JOIN x b ON b.period = a.period AND b.w = a.w AND b.s = a.s AND b.family = a.family
                   AND b.sku <> a.sku AND b.d = a.d AND NOT b.short
  WHERE a.short GROUP BY ALL
), back AS (
  SELECT t.*,
         least(greatest(coalesce(c.extra, 0), 0), t.units_missing) * t.price AS usd_waited,
         least(greatest(coalesce(o.extra, 0), 0), t.units_missing) * coalesce(o.price, 0) AS usd_switched
  FROM totals t
  LEFT JOIN came_back c USING (period, w, s, sku)
  LEFT JOIN other o USING (period, w, s, sku)
)
SELECT *, greatest(0, usd_missing - usd_waited - usd_switched) AS usd_lost FROM back;

-- rule: cannot_be_separated | When the causes cannot be told apart | No stock file; a product younger than the normal weeks; promotion and empty shelf on exactly the same days; or hardly any ordinary day left.
CREATE TABLE cannot AS
SELECT w, s, sku,
       CASE WHEN sum(unknown_days) > 0 THEN 'stock_file'
            WHEN min(days_on_record) < getvariable('days_needed') THEN 'young'
            WHEN bool_or(short_days >= 7 AND both_days = short_days AND both_days = promo_days) THEN 'same_days'
            WHEN min(days_used) < 14 OR min(coalesce(ordinary_days, 0)) < 7 THEN 'too_few_days'
       END AS why
FROM (
  SELECT k.*, n.days_on_record, n.days_used
  FROM demand_level k
  JOIN (SELECT DISTINCT period, w, s, sku, days_on_record, days_used FROM normal) n USING (period, w, s, sku)
) GROUP BY ALL;

-- rule: split_into_steps | The steps, in a fixed order | Change one thing at a time from the earlier four weeks to these: first what shoppers wanted, then promotions, then price, then the shelf (so missed units are counted at the price and promotion of the day they were missed). What no cause explains is its own step and is never added to demand.
CREATE TABLE steps AS
WITH f AS (
  SELECT e.period, e.w, e.s, e.sku, e.i, e.base * k.level AS want, e.promo_units * e.deal AS promo,
         e.price_units * e.regular_price AS price,
         e.base * e.promo_units * e.price_units * k.level * e.paid_price AS full_usd
  FROM expected e JOIN demand_level k USING (period, w, s, sku)
), pairs AS (
  SELECT a.w, a.s, a.sku,
         sum((b.want - a.want) * a.promo * a.price) AS demand,
         sum(b.want * (b.promo - a.promo) * a.price) AS promo,
         sum(b.want * b.promo * (b.price - a.price)) AS price,
         sum(b.want * (b.promo - a.promo) * b.price) AS promo_if_after_price,
         sum(b.want * a.promo * (b.price - a.price)) AS price_if_before_promo,
         sum((b.want - a.want) * b.promo * a.price) AS demand_if_after_promo,
         sum(a.want * (b.promo - a.promo) * a.price) AS promo_if_before_demand,
         sum(a.full_usd) AS expected_before, sum(b.full_usd) AS expected_after
  FROM f a JOIN f b ON b.w = a.w AND b.s = a.s AND b.sku = a.sku AND b.i = a.i AND a.period = 'prev' AND b.period = 'now'
  GROUP BY ALL
), money AS (
  SELECT d.w, d.s, d.sku, d.family,
         coalesce(sum(d.revenue) FILTER (WHERE r.period = 'prev'), 0) AS before,
         coalesce(sum(d.revenue) FILTER (WHERE r.period = 'now'), 0) AS after,
         count(*) FILTER (WHERE r.period = 'now' AND d.short) AS empty_days,
         count(*) FILTER (WHERE d.state = 'unknown') AS unknown_days
  FROM day d JOIN report_periods r ON d.d BETWEEN r.start AND r.start + 27
  GROUP BY ALL
)
SELECT m.*, p.demand, p.promo, p.price, p.promo_if_after_price, p.price_if_before_promo,
       p.demand_if_after_promo, p.promo_if_before_demand,
       coalesce(a.usd_lost, 0) - coalesce(b.usd_lost, 0) AS shelf,
       coalesce(a.usd_lost, 0) AS lost_before, coalesce(b.usd_lost, 0) AS lost_after,
       p.expected_before, p.expected_after,
       CASE WHEN m.unknown_days > 0 THEN 'stock_file'
            WHEN c.w IS NULL OR p.w IS NULL THEN coalesce(c.why, 'young')
            ELSE c.why END AS why
FROM money m
LEFT JOIN pairs p USING (w, s, sku)
LEFT JOIN lost a ON a.period = 'prev' AND a.w = m.w AND a.s = m.s AND a.sku = m.sku
LEFT JOIN lost b ON b.period = 'now' AND b.w = m.w AND b.s = m.s AND b.sku = m.sku
LEFT JOIN cannot c ON c.w = m.w AND c.s = m.s AND c.sku = m.sku;
