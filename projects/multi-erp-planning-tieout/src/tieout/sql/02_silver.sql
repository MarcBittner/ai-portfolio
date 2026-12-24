-- Silver: one enterprise key, eaches and US dollars. A line that cannot be proved gets a reason and is held.
CREATE TABLE silver_priced AS
SELECT b.source, b.line_no, b.item, b.customer AS source_customer, b.unit, b.ship_date,
       x.sku, p.family, p.price_cents, u.eaches, c.key AS customer,
       b.qty AS src_qty, b.amount AS src_amount,
       CAST(b.qty * u.eaches AS BIGINT) AS units,
       to_usd(b.amount, fx.rate_e4) AS usd_cents,
       l.item IS NOT NULL AS is_left_out
FROM bronze_line b
JOIN fx ON fx.currency = b.currency
LEFT JOIN left_out l ON l.source = b.source AND l.item = b.item
LEFT JOIN item_crosswalk x ON x.source = b.source AND x.item = b.item AND b.ship_date BETWEEN x.valid_from AND x.valid_to
LEFT JOIN product p ON p.sku = x.sku
LEFT JOIN item_master u ON u.source = b.source AND u.item = b.item AND u.unit = b.unit
LEFT JOIN customer_crosswalk c ON c.source = b.source AND c.customer = b.customer
WHERE b.source IN ('ibmi', 'sap');

-- A wrong pack size passes every control total, because the totals are in cases. Only the price gives it away.
CREATE TABLE price_check AS
SELECT s.source, s.item, s.unit, s.sku, s.eaches, any_value(s.price_cents) AS price_cents,
       CAST(sum(s.usd_cents) AS BIGINT) AS usd_cents, CAST(sum(s.src_qty) AS BIGINT) AS src_qty,
       sum(s.usd_cents) / (sum(s.units) * any_value(s.price_cents)) AS ratio
FROM silver_priced s
WHERE NOT s.is_left_out AND s.sku IS NOT NULL AND s.eaches IS NOT NULL AND s.src_qty > 0
GROUP BY s.source, s.item, s.unit, s.sku, s.eaches;

CREATE TABLE silver_recorded AS
SELECT s.*,
       CASE WHEN s.is_left_out THEN 'left_out'
            WHEN s.sku IS NULL THEN 'item'
            WHEN s.eaches IS NULL THEN 'pack'
            WHEN k.item IS NULL AND (r.ratio < 0.6 OR r.ratio > 1.67) THEN 'pack'
            WHEN s.customer IS NULL THEN 'customer'
       END AS reason
FROM silver_priced s
LEFT JOIN price_check r ON r.source = s.source AND r.item = s.item AND r.unit = s.unit AND r.sku = s.sku
LEFT JOIN pack_confirmed k ON k.source = s.source AND k.item = s.item AND k.unit = s.unit;

-- Item history that says how a family total divides over SKUs.
CREATE TABLE silver_history AS
SELECT b.line_no, b.item, c.key AS customer, cu.channel, f.family, x.sku,
       CAST(greatest(b.qty, 0) AS BIGINT) AS units, CAST(greatest(b.amount, 0) AS BIGINT) AS usd_cents
FROM bronze_line b
JOIN (SELECT DISTINCT item, family_code FROM item_master WHERE source = 'jde') i ON i.item = b.item
JOIN family f ON f.code = i.family_code
LEFT JOIN item_crosswalk x ON x.source = 'jde' AND x.item = b.item
     AND (SELECT min(day) FROM calendar WHERE fiscal IS NOT NULL) BETWEEN x.valid_from AND x.valid_to
LEFT JOIN customer_crosswalk c ON c.source = 'jde' AND c.customer = b.customer
LEFT JOIN customer cu ON cu.key = c.key
LEFT JOIN left_out l ON l.source = 'jde' AND l.item = b.item
WHERE b.source = 'jde_mix' AND l.item IS NULL;
