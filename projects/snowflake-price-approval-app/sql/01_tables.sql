CREATE TABLE IF NOT EXISTS product (
  sku VARCHAR PRIMARY KEY, name VARCHAR, family VARCHAR,
  list_price DECIMAL(12,2), unit_cost DECIMAL(12,2)
);
CREATE TABLE IF NOT EXISTS discount_policy (
  family VARCHAR PRIMARY KEY,
  rep_limit_pct DECIMAL(5,2), manager_limit_pct DECIMAL(5,2), floor_margin_pct DECIMAL(5,2)
);
CREATE TABLE IF NOT EXISTS app_user (
  username VARCHAR PRIMARY KEY, full_name VARCHAR, role VARCHAR, region VARCHAR
);
CREATE TABLE IF NOT EXISTS price_request (
  request_id VARCHAR PRIMARY KEY, region VARCHAR, account VARCHAR, sku VARCHAR,
  quantity INTEGER, discount_pct DECIMAL(5,2), reason VARCHAR,
  raised_by VARCHAR, raised_at TIMESTAMP, status VARCHAR,
  decided_by VARCHAR, decided_at TIMESTAMP
);
