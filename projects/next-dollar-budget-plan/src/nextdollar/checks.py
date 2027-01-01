"""Reconcile what the ad platforms received with the shop's own orders."""

# Two copies of a purchase are one only when the event name and the event id are the same
# and the second arrives within 48 hours of the first.
COUNTED = """
WITH numbered AS (
  SELECT *, MIN(event_time) OVER (PARTITION BY brand, channel, event_name, event_id) AS first_time,
         ROW_NUMBER() OVER (PARTITION BY brand, channel, event_name, event_id
                            ORDER BY event_time, source DESC) AS n
  FROM events WHERE event_id IS NOT NULL
), counted AS (
  SELECT brand, channel, order_name, new_customer FROM numbered
  WHERE n = 1 OR DATEDIFF('second', first_time, event_time) > 172800
  UNION ALL
  SELECT brand, channel, order_name, new_customer FROM events WHERE event_id IS NULL
)
"""

PLATFORM_CLAIM = COUNTED + """
SELECT brand, channel, COUNT(*) AS new_customers FROM counted WHERE new_customer GROUP BY brand, channel
"""

CORRECTED_CLAIM = """
SELECT e.brand, e.channel, COUNT(DISTINCT e.order_name) AS new_customers
FROM events e JOIN orders o ON o.name = e.order_name
WHERE e.new_customer AND o.cancelledAt IS NULL AND NOT o.test
GROUP BY e.brand, e.channel
"""

DOUBLED = COUNTED + """
, twice AS (
  SELECT brand, channel, order_name FROM counted WHERE order_name IS NOT NULL
  GROUP BY brand, channel, order_name HAVING COUNT(*) > 1
)
SELECT t.brand, t.channel, t.order_name, o.createdAt,
  CASE WHEN COUNT(*) > COUNT(e.event_id) THEN 'copy_without_id'
       WHEN COUNT(DISTINCT e.event_name) > 1 THEN 'names_differ'
       WHEN DATEDIFF('second', MIN(e.event_time), MAX(e.event_time)) > 172800 THEN 'too_far_apart'
       ELSE 'ids_differ' END AS kind
FROM twice t
JOIN events e ON e.order_name = t.order_name AND e.brand = t.brand AND e.channel = t.channel
JOIN orders o ON o.name = t.order_name
GROUP BY t.brand, t.channel, t.order_name, o.createdAt
"""

NOT_NEW = """
SELECT e.brand, e.channel, o.name, o.createdAt,
  CASE WHEN o.cancelledAt IS NOT NULL THEN 'cancelled_counted'
       WHEN o.test THEN 'test_counted'
       WHEN o.renewal OR EXISTS (SELECT 1 FROM orders p WHERE p.customer = o.customer
             AND p.brand = o.brand AND p.createdAt < o.createdAt AND p.cancelledAt IS NULL
             AND NOT p.test) THEN 'renewal_as_new'
       ELSE 'other_brand_as_new' END AS kind
FROM events e JOIN orders o ON o.name = e.order_name
WHERE e.new_customer AND (o.cancelledAt IS NOT NULL OR o.test OR o.renewal OR EXISTS (
  SELECT 1 FROM orders p WHERE p.customer = o.customer AND p.createdAt < o.createdAt
    AND p.cancelledAt IS NULL AND NOT p.test))
"""

REFUNDS = """
SELECT o.brand, o.channel, o.name, o.createdAt, 'refund_missing' AS kind
FROM orders o JOIN refunds r ON r.order_name = o.name
GROUP BY o.brand, o.channel, o.name, o.createdAt, o.totalRefundedSet
HAVING SUM(r.amount) > o.totalRefundedSet + 0.01
"""

MARKETPLACE = """
SELECT brand, channel, name, createdAt, 'marketplace_customer' AS kind
FROM orders WHERE salesChannel = 'marketplace' AND customer IS NOT NULL
"""


def _claims(con, sql):
    return {(brand, channel): n for brand, channel, n in con.execute(sql).fetchall()}


def platform_claim(con):
    return _claims(con, PLATFORM_CLAIM)


def corrected_claim(con):
    return _claims(con, CORRECTED_CLAIM)


def run(con):
    """One finding for each kind of fault in each brand and channel, largest first."""
    groups = {}
    for sql in (DOUBLED, NOT_NEW, REFUNDS, MARKETPLACE):
        for brand, channel, name, created, kind in con.execute(sql).fetchall():
            groups.setdefault((kind, brand, channel), []).append((created, name))
    findings = [
        {"kind": kind, "brand": brand, "channel": channel, "orders": len({n for _, n in found}),
         "began": min(found)[0].date().isoformat(), "names": [n for _, n in sorted(found)]}
        for (kind, brand, channel), found in groups.items()
    ]
    return sorted(findings, key=lambda f: (-f["orders"], f["kind"], f["brand"]))
