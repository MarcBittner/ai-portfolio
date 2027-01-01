CREATE TABLE orders (order_id TEXT PRIMARY KEY, customer TEXT NOT NULL, delivered_on TEXT, shipping_cents INTEGER NOT NULL);
CREATE TABLE order_lines (order_id TEXT NOT NULL, line INTEGER NOT NULL, item TEXT NOT NULL,
  price_cents INTEGER NOT NULL, PRIMARY KEY (order_id, line));
CREATE TABLE earlier_refunds (order_id TEXT NOT NULL, line INTEGER NOT NULL, refunded_on TEXT NOT NULL,
  PRIMARY KEY (order_id, line));
CREATE TABLE runs (run_id INTEGER PRIMARY KEY, context TEXT NOT NULL, criteria TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'started', stops INTEGER NOT NULL DEFAULT 0);
CREATE TABLE steps (run_id INTEGER NOT NULL, request_id INTEGER NOT NULL, step TEXT NOT NULL, attempt INTEGER NOT NULL,
  given TEXT NOT NULL, left_out TEXT NOT NULL, output TEXT NOT NULL, ok INTEGER NOT NULL, reason TEXT NOT NULL,
  input_tokens INTEGER NOT NULL, output_tokens INTEGER NOT NULL, cost_usd REAL NOT NULL,
  PRIMARY KEY (run_id, request_id, step, attempt));
