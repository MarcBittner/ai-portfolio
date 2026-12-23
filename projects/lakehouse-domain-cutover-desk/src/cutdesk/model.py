"""Medallion rules. The same SQL and expectations run here on DuckDB and are written into the bundle."""

# name, condition a row must meet to reach silver
EXPECTATIONS = [
    ("known_customer", "customer_id IN (SELECT customer_id FROM silver_customers)"),
    ("positive_amount", "CAST(amount AS DECIMAL(12,2)) > 0"),
]

SILVER_CUSTOMERS = """
SELECT customer_id, full_name, email, tax_id, region,
       CAST(changed_on AS DATE) AS valid_from,
       LEAD(CAST(changed_on AS DATE)) OVER (PARTITION BY customer_id ORDER BY changed_on) AS valid_to
FROM bronze_customers
"""

LATEST_ORDERS = """
SELECT order_id, customer_id, order_date, amount, status, updated_at, source_file
FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC, source_file) AS rn
  FROM bronze_orders
) ranked
WHERE rn = 1
"""

SILVER_ORDERS = """
SELECT order_id, customer_id, CAST(order_date AS DATE) AS order_date,
       CAST(amount AS DECIMAL(12,2)) AS amount, status
FROM latest_orders
WHERE {expectations}
""".format(expectations=" AND ".join(f"({c})" for _, c in EXPECTATIONS))

# SCD type 2 join: each order takes the region the customer had on the order date.
GOLD = """
SELECT o.order_date, c.region, CAST(SUM(o.amount) AS DECIMAL(12,2)) AS revenue
FROM silver_orders o
JOIN silver_customers c ON c.customer_id = o.customer_id
 AND (o.order_date >= c.valid_from OR c.valid_from = (
      SELECT MIN(valid_from) FROM silver_customers f WHERE f.customer_id = o.customer_id))
 AND (c.valid_to IS NULL OR o.order_date < c.valid_to)
WHERE o.status = 'paid'
GROUP BY o.order_date, c.region
"""

CLASSES = ["public", "internal", "confidential", "personal"]

# column -> classification as onboarded; None means nobody has decided yet
COLUMNS = {
    "customer_id": "internal",
    "full_name": "personal",
    "email": "personal",
    "tax_id": None,
    "region": "internal",
}

PRINCIPALS = {
    "sales_west": {"label": "Sales analyst, west", "region": "west", "personal": False, "confidential": False},
    "finance": {"label": "Finance analyst, all regions", "region": None, "personal": False,
                "confidential": True},
    "data_owner": {"label": "Data owner", "region": None, "personal": True, "confidential": True},
}

GROUPS = {"personal": "orders_data_owners", "confidential": "orders_finance"}


def mask_expr(column: str, cls: str | None, principal: dict) -> str:
    """What one principal reads for one column. Unclassified columns are hidden from everyone."""
    if cls in ("public", "internal"):
        return column
    if cls == "personal" and principal["personal"]:
        return column
    if cls == "confidential" and principal["confidential"]:
        return column
    if column == "email":
        return "'***@' || split_part(email, '@', 2) AS email"
    return f"'***' AS {column}"
