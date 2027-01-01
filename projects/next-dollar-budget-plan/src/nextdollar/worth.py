"""What a customer is worth: contribution margin summed by month since the first order."""

CURVES = """
WITH valid AS (
  SELECT * FROM orders WHERE cancelledAt IS NULL AND NOT test AND salesChannel = 'shop'
), firsts AS (
  SELECT customer, MIN(createdAt) AS first_at, MIN_BY(brand, createdAt) AS brand,
         MIN_BY(channel, createdAt) AS channel
  FROM valid GROUP BY customer
), groups AS (
  SELECT brand, channel, CAST(DATE_TRUNC('month', first_at) AS DATE) AS joined, COUNT(*) AS size
  FROM firsts GROUP BY 1, 2, 3
), margin AS (
  SELECT f.brand, f.channel, CAST(DATE_TRUNC('month', f.first_at) AS DATE) AS joined,
         DATEDIFF('month', f.first_at, v.createdAt) + 1 AS month_no,
         SUM(v.currentTotalPriceSet - v.totalRefundedSet - v.productCost - v.shippingCost
             - v.paymentFee) AS margin
  FROM valid v JOIN firsts f ON f.customer = v.customer GROUP BY 1, 2, 3, 4
)
SELECT g.brand, g.channel, m.month_no, SUM(COALESCE(x.margin, 0)) / SUM(g.size) AS margin_per_customer,
       COUNT(*) AS groups_old_enough, SUM(g.size) AS customers
FROM groups g
JOIN months m ON m.month_no <= DATEDIFF('month', g.joined, CAST(? AS DATE)) + 1 AND m.month_no <= ?
LEFT JOIN margin x ON x.brand = g.brand AND x.channel = g.channel AND x.joined = g.joined
  AND x.month_no = m.month_no
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3
"""


def curves(con, last_month, months=12):
    """{(brand, channel): [margin summed through month 1, through month 2, ...]}"""
    out = {}
    for brand, channel, _, per_customer, _, _ in con.execute(CURVES, [last_month, months]).fetchall():
        curve = out.setdefault((brand, channel), [])
        curve.append(round((curve[-1] if curve else 0) + per_customer, 4))
    return out


def payback(curve, cost):
    """First month in which the summed margin covers the cost, or None within the months seen."""
    return next((month for month, total in enumerate(curve, start=1) if total >= cost), None)
