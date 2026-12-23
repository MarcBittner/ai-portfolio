"""The SQL the pipeline runs. The page shows these strings, so what you read is what ran."""

SCHEMA = """
CREATE TABLE clicks (batch INT, click_id TEXT, creator TEXT, shopper TEXT, brand TEXT, clicked_at TIMESTAMP);
CREATE TABLE raw_orders (seq BIGINT, batch INT, order_id TEXT, shopper TEXT, brand TEXT, amount DOUBLE,
                         ordered_at TIMESTAMP);
CREATE TABLE returns (batch INT, order_id TEXT);
CREATE TABLE brand_report (day DATE, brand TEXT, orders INT, sales DOUBLE);
CREATE TABLE commission (brand TEXT, rate DOUBLE, typical_price DOUBLE);
CREATE TABLE fact_earnings (day DATE, order_id TEXT, brand TEXT, creator TEXT, sales DOUBLE, commission DOUBLE,
                            returned BOOLEAN);
CREATE TABLE held (order_id TEXT, seq BIGINT);
"""

# Latest delivery of each order wins; a row far above the brand's usual price is not trusted.
ORDERS_VIEW = """
CREATE OR REPLACE VIEW orders AS
SELECT seq, order_id, shopper, brand, amount, ordered_at FROM (
  SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY seq DESC) AS newest FROM raw_orders
) WHERE newest = 1
"""

# Last click by the same shopper, on the same brand, in the 7 days before the order.
BUILD_DAYS = """
INSERT INTO fact_earnings
WITH candidate AS (
  SELECT o.order_id, o.brand, o.amount, o.ordered_at, c.creator,
         row_number() OVER (PARTITION BY o.order_id ORDER BY c.clicked_at DESC, c.click_id) AS recency
  FROM orders o
  LEFT JOIN clicks c ON c.shopper = o.shopper AND c.brand = o.brand
       AND c.clicked_at <= o.ordered_at AND c.clicked_at > o.ordered_at - INTERVAL 7 DAY
  WHERE CAST(o.ordered_at AS DATE) IN (SELECT unnest(?::DATE[]))
    AND o.order_id NOT IN (SELECT order_id FROM held)
)
SELECT CAST(a.ordered_at AS DATE), a.order_id, a.brand, a.creator, a.amount,
       CASE WHEN a.creator IS NULL OR r.order_id IS NOT NULL THEN 0 ELSE round(a.amount * m.rate, 2) END,
       r.order_id IS NOT NULL
FROM candidate a
JOIN commission m ON m.brand = a.brand
LEFT JOIN (SELECT DISTINCT order_id FROM returns) r ON r.order_id = a.order_id
WHERE a.recency = 1
"""

# Which days does this delivery change? New or resent orders, returns, and orders a new click could reach.
CHANGED_DAYS = """
SELECT CAST(ordered_at AS DATE) FROM raw_orders WHERE batch = $day
UNION SELECT CAST(o.ordered_at AS DATE) FROM orders o JOIN returns r USING (order_id) WHERE r.batch = $day
UNION SELECT CAST(o.ordered_at AS DATE) FROM orders o JOIN clicks c
      ON c.shopper = o.shopper AND c.brand = o.brand AND c.clicked_at <= o.ordered_at
     AND c.clicked_at > o.ordered_at - INTERVAL 7 DAY WHERE c.batch = $day
"""

PRICE_CHECK = """
SELECT o.order_id, o.seq, o.brand, o.amount, m.typical_price
FROM orders o JOIN commission m ON m.brand = o.brand
WHERE o.amount > m.typical_price * 10
ORDER BY o.order_id
"""

UNIQUE_CHECK = """
SELECT order_id FROM fact_earnings GROUP BY order_id HAVING count(*) > 1
"""

RECONCILE = """
WITH ours AS (SELECT day, brand, count(*) AS orders, sum(sales) AS sales FROM fact_earnings GROUP BY day, brand)
SELECT b.day, b.brand, b.orders, coalesce(o.orders, 0), round(b.sales, 2), round(coalesce(o.sales, 0), 2)
FROM brand_report b LEFT JOIN ours o ON o.day = b.day AND o.brand = b.brand
WHERE b.day <= ?::DATE
ORDER BY b.day, b.brand
"""

CREATOR_EARNINGS = """
SELECT creator, count(*) FILTER (WHERE NOT returned) AS orders,
       round(sum(sales) FILTER (WHERE NOT returned), 2) AS sales, round(sum(commission), 2) AS commission
FROM fact_earnings WHERE creator IS NOT NULL
GROUP BY creator ORDER BY commission DESC, creator
"""
