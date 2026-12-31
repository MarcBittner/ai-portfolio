"""The SQL the page runs, word for word (SQLite). Order of the list is the order of the run."""

SILVER_ORDERS = """CREATE TABLE silver_orders AS
WITH ranked AS (
  SELECT line_no, order_id, to_date(order_date) AS order_date, customer_id, product_id,
         to_int(qty) AS qty, to_cents(amount) AS amount_cents,
         ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC, line_no DESC) AS version
  FROM bronze_orders
  WHERE line_no NOT IN (SELECT line_no FROM quarantine WHERE file = 'orders.csv')
)
SELECT line_no, order_id, order_date, customer_id, product_id, qty, amount_cents
FROM ranked WHERE version = 1"""

QUARANTINE = """INSERT INTO quarantine (file, line_no, reason, cents)
SELECT 'orders.csv', line_no,
  CASE WHEN order_id = '' THEN 'no order_id'
       WHEN to_date(order_date) IS NULL THEN 'order_date is not YYYY-MM-DD: ' || order_date
       WHEN to_int(qty) IS NULL THEN 'qty is not a whole number: ' || qty
       ELSE 'amount cannot be read: ' || amount END,
  guess_cents(amount)
FROM bronze_orders
WHERE order_id = '' OR to_date(order_date) IS NULL OR to_int(qty) IS NULL OR to_cents(amount) IS NULL"""

DIM_CUSTOMER_ALL = """CREATE TABLE gold_dim_customer AS
SELECT customer_id, name, region, email FROM bronze_customers"""

DIM_CUSTOMER_LATEST = """CREATE TABLE gold_dim_customer AS
SELECT customer_id, name, region, email FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY updated_at DESC, line_no DESC) AS version
  FROM bronze_customers
) WHERE version = 1"""

UNKNOWN_MEMBERS = """INSERT INTO gold_dim_customer
SELECT DISTINCT customer_id, 'Not in CRM yet (' || customer_id || ')', 'Unassigned', ''
FROM silver_orders WHERE customer_id NOT IN (SELECT customer_id FROM gold_dim_customer)"""

DIM_PRODUCT = """CREATE TABLE gold_dim_product AS
SELECT DISTINCT product_id, name, category FROM bronze_products"""

FACT = """CREATE TABLE gold_fact_sales AS
SELECT o.line_no, o.order_id, o.order_date, substr(o.order_date, 1, 7) AS month,
       o.customer_id, o.product_id, c.region, p.category, o.qty, o.amount_cents
FROM silver_orders o
JOIN gold_dim_customer c ON c.customer_id = o.customer_id
JOIN gold_dim_product p ON p.product_id = o.product_id"""

REPORT = """SELECT region, month, SUM(amount_cents) AS amount_cents, COUNT(*) AS orders
FROM gold_fact_sales GROUP BY region, month ORDER BY region, month"""

# report column, gold, silver, source file column, rule
LINEAGE = [
    ("region", "gold_fact_sales.region", "gold_dim_customer.region", "customers.csv: region", "joined on customer_id"),
    ("month", "gold_fact_sales.month", "silver_orders.order_date", "orders.csv: order_date", "first 7 characters"),
    ("amount", "gold_fact_sales.amount_cents", "silver_orders.amount_cents", "orders.csv: amount",
     "read as whole cents; latest version of each order_id"),
    ("orders", "gold_fact_sales.order_id", "silver_orders.order_id", "orders.csv: order_id", "one row per order"),
]
