"""Tables. Order columns keep the field names of Shopify's Order object."""

TABLES = """
CREATE TABLE orders (name VARCHAR, createdAt TIMESTAMP, cancelledAt TIMESTAMP, test BOOLEAN,
  customer VARCHAR, brand VARCHAR, channel VARCHAR, salesChannel VARCHAR, currentTotalPriceSet DOUBLE,
  totalRefundedSet DOUBLE, productCost DOUBLE, shippingCost DOUBLE, paymentFee DOUBLE, renewal BOOLEAN);
CREATE TABLE events (brand VARCHAR, channel VARCHAR, source VARCHAR, event_name VARCHAR, event_id VARCHAR,
  order_name VARCHAR, event_time TIMESTAMP, new_customer BOOLEAN);
CREATE TABLE refunds (order_name VARCHAR, refundedAt TIMESTAMP, amount DOUBLE);
CREATE TABLE ad_spend (month DATE, brand VARCHAR, channel VARCHAR, spend DOUBLE);
CREATE TABLE market_claims (month DATE, brand VARCHAR, claimed_new INTEGER);
CREATE TABLE region_tests (brand VARCHAR, channel VARCHAR, kind VARCHAR, pair INTEGER, arm VARCHAR,
  region VARCHAR, spend DOUBLE, new_customers INTEGER, starts DATE, ends DATE);
CREATE TABLE months (month_no INTEGER);
INSERT INTO months VALUES (1),(2),(3),(4),(5),(6),(7),(8),(9),(10),(11),(12);
"""


def create(con):
    con.execute(TABLES)
