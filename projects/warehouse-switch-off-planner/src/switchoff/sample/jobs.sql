-- job: load_customers | nightly
MERGE dw.dim_customer AS t
USING (SELECT customer_id, name, ISNULL(city, 'unknown') AS city, trade_type FROM stg.customers) AS s
   ON t.customer_id = s.customer_id
WHEN MATCHED THEN UPDATE SET name = s.name, city = s.city, trade_type = s.trade_type
WHEN NOT MATCHED THEN INSERT (customer_id, name, city, trade_type) VALUES (s.customer_id, s.name, s.city, s.trade_type);

-- job: load_products | nightly
MERGE dw.dim_product AS t
USING (SELECT p.product_id, p.name, p.supplier_id, pr.list_price
         FROM stg.products p LEFT JOIN stg.prices pr ON pr.product_id = p.product_id) AS s
   ON t.product_id = s.product_id
WHEN MATCHED THEN UPDATE SET name = s.name, supplier_id = s.supplier_id, list_price = s.list_price
WHEN NOT MATCHED THEN INSERT (product_id, name, supplier_id, list_price) VALUES (s.product_id, s.name, s.supplier_id, s.list_price);

-- job: load_branches | nightly
TRUNCATE TABLE dw.dim_branch;
INSERT INTO dw.dim_branch (branch_id, branch, region) SELECT branch_id, branch, region FROM stg.branches;

-- job: load_sales | nightly
INSERT INTO dw.fact_sales (order_date, branch_id, customer_id, product_id, qty, net_amount, cost_amount)
SELECT CONVERT(date, o.ordered_at, 103), o.branch_id, o.customer_id, l.product_id, l.qty, l.net_amount, l.cost_amount
  FROM stg.orders o WITH (NOLOCK)
  JOIN stg.order_lines l WITH (NOLOCK) ON l.order_id = o.order_id
 WHERE o.ordered_at >= DATEADD(day, -3, GETDATE());

-- job: build_sales_by_day | nightly
SELECT s.order_date, s.branch_id, SUM(s.net_amount) AS net_amount, COUNT(DISTINCT s.customer_id) AS customers
  INTO #day
  FROM dw.fact_sales s GROUP BY s.order_date, s.branch_id;
TRUNCATE TABLE mart.sales_by_day;
INSERT INTO mart.sales_by_day (order_date, week, branch, region, net_amount, customers)
SELECT d.order_date, c.week, b.branch, b.region, d.net_amount, d.customers
  FROM #day d JOIN dw.dim_branch b ON b.branch_id = d.branch_id JOIN dw.dim_date c ON c.day = d.order_date;

-- job: build_branch_pack | nightly
TRUNCATE TABLE mart.branch_pack;
INSERT INTO mart.branch_pack (branch, best_customer, net_amount)
SELECT b.branch, x.name, x.net_amount
  FROM dw.dim_branch b
 CROSS APPLY (SELECT TOP 10 c.name, SUM(s.net_amount) AS net_amount
                FROM dw.fact_sales s JOIN dw.dim_customer c ON c.customer_id = s.customer_id
               WHERE s.branch_id = b.branch_id GROUP BY c.name ORDER BY SUM(s.net_amount) DESC) x;

-- job: build_margin | nightly
TRUNCATE TABLE mart.margin_by_product;
INSERT INTO mart.margin_by_product (product_id, name, net_amount, margin)
SELECT p.product_id, p.name, SUM(s.net_amount), SUM(s.net_amount - s.cost_amount)
  FROM dw.fact_sales s, dw.dim_product p
 WHERE p.product_id = s.product_id GROUP BY p.product_id, p.name;

-- job: refresh_sales_cube_2019 | nightly
-- Built for the 2019 board pack.
DELETE FROM mart.sales_cube_2019;
INSERT INTO mart.sales_cube_2019 (region, trade_type, product_id, order_month, net_amount, qty)
SELECT b.region, c.trade_type, s.product_id, CONVERT(char(7), s.order_date, 120), SUM(s.net_amount), SUM(s.qty)
  FROM dw.fact_sales s
  JOIN dw.dim_branch b ON b.branch_id = s.branch_id
  JOIN dw.dim_customer c ON c.customer_id = s.customer_id
 GROUP BY b.region, c.trade_type, s.product_id, CONVERT(char(7), s.order_date, 120) WITH CUBE;

-- job: load_stock | nightly
INSERT INTO dw.fact_stock (moved_on, branch_id, product_id, qty_in, qty_out)
SELECT CAST(moved_at AS date), branch_id, product_id, qty_in, qty_out FROM stg.stock_moves WHERE moved_at >= CAST(GETDATE() - 1 AS date);

-- job: snapshot_stock | nightly
DECLARE @day date = DATEADD(day, -7, GETDATE());
WHILE @day < CAST(GETDATE() AS date)
BEGIN
  DELETE FROM dw.stock_snapshot_daily WHERE snapshot_day = @day;
  INSERT INTO dw.stock_snapshot_daily (snapshot_day, branch_id, product_id, qty_on_hand)
  SELECT @day, branch_id, product_id, SUM(qty_in - qty_out) FROM dw.fact_stock WHERE moved_on <= @day GROUP BY branch_id, product_id;
  SET @day = DATEADD(day, 1, @day);
END;

-- job: build_stock_cover | nightly
TRUNCATE TABLE mart.stock_cover;
INSERT INTO mart.stock_cover (branch_id, product_id, qty_on_hand, days_cover)
SELECT k.branch_id, k.product_id, k.qty_on_hand, k.qty_on_hand / NULLIF(k.sold_per_day, 0)
  FROM (SELECT branch_id, product_id, SUM(qty_in - qty_out) AS qty_on_hand,
               SUM(CASE WHEN moved_on > GETDATE() - 28 THEN qty_out ELSE 0 END) / 28.0 AS sold_per_day
          FROM dw.fact_stock GROUP BY branch_id, product_id) k;

-- job: load_counts | yearly
INSERT INTO dw.fact_counts (counted_on, branch_id, product_id, qty_counted, qty_expected)
SELECT c.counted_on, c.branch_id, c.product_id, c.qty, SUM(f.qty_in - f.qty_out)
  FROM stg.counts c JOIN dw.fact_stock f ON f.branch_id = c.branch_id AND f.product_id = c.product_id AND f.moved_on <= c.counted_on
 GROUP BY c.counted_on, c.branch_id, c.product_id, c.qty;

-- job: load_ledger | nightly
INSERT INTO dw.fact_ledger (posted_on, account, branch_id, amount, supplier_id)
SELECT CONVERT(date, posted, 103), account, branch_id, amount, supplier_id FROM stg.ledger WITH (NOLOCK);

-- job: build_month_end | monthly
TRUNCATE TABLE mart.month_end;
INSERT INTO mart.month_end (account, region, jan, feb, mar, apr, may, jun, jul, aug, sep, oct, nov, dec)
SELECT account, region, [1], [2], [3], [4], [5], [6], [7], [8], [9], [10], [11], [12]
  FROM (SELECT l.account, b.region, MONTH(l.posted_on) AS m, l.amount
          FROM dw.fact_ledger l JOIN dw.dim_branch b ON b.branch_id = l.branch_id) q
 PIVOT (SUM(amount) FOR m IN ([1], [2], [3], [4], [5], [6], [7], [8], [9], [10], [11], [12])) p;

-- job: build_year_end | yearly
DECLARE @supplier int;
DECLARE open_orders CURSOR FOR SELECT DISTINCT supplier_id FROM dw.fact_purchases WHERE invoiced = 0;
OPEN open_orders;
FETCH NEXT FROM open_orders INTO @supplier;
WHILE @@FETCH_STATUS = 0
BEGIN
  INSERT INTO mart.year_end_accruals (supplier_id, supplier, amount)
  SELECT d.supplier_id, d.name, SUM(p.amount)
    FROM dw.fact_purchases p JOIN dw.dim_supplier d ON d.supplier_id = p.supplier_id
   WHERE p.supplier_id = @supplier AND p.invoiced = 0 GROUP BY d.supplier_id, d.name;
  FETCH NEXT FROM open_orders INTO @supplier;
END;
CLOSE open_orders;
DEALLOCATE open_orders;

-- job: build_tax_pack | yearly
INSERT INTO mart.tax_pack (tax_year, region, sales_tax)
SELECT YEAR(l.posted_on), b.region, SUM(l.amount)
  FROM dw.fact_ledger l JOIN dw.dim_branch b ON b.branch_id = l.branch_id
 WHERE l.account = '2200' GROUP BY YEAR(l.posted_on), b.region;

-- job: load_purchases | nightly
TRUNCATE TABLE dw.dim_supplier;
INSERT INTO dw.dim_supplier (supplier_id, name, rebate_rate) SELECT supplier_id, name, rebate_rate FROM stg.suppliers;
INSERT INTO dw.fact_purchases (ordered_on, supplier_id, product_id, qty, amount, delivered_on, invoiced)
SELECT ordered_on, supplier_id, product_id, qty, amount, delivered_on, invoiced FROM stg.purchase_orders;

-- job: build_supplier_score | monthly
TRUNCATE TABLE mart.supplier_score;
INSERT INTO mart.supplier_score (supplier_id, name, late_share)
SELECT d.supplier_id, d.name, AVG(CASE WHEN DATEDIFF(day, p.ordered_on, p.delivered_on) > 10 THEN 1.0 ELSE 0 END)
  FROM dw.fact_purchases p JOIN dw.dim_supplier d ON d.supplier_id = p.supplier_id GROUP BY d.supplier_id, d.name;

-- job: build_supplier_score_v1 | monthly
TRUNCATE TABLE mart.supplier_score_v1;
INSERT INTO mart.supplier_score_v1 (supplier_id, orders, amount)
SELECT supplier_id, COUNT(*), SUM(amount) FROM dw.fact_purchases GROUP BY supplier_id;

-- job: build_rebate_claims | on request
TRUNCATE TABLE mart.rebate_claims;
INSERT INTO mart.rebate_claims (supplier_id, name, amount, claim)
SELECT d.supplier_id, d.name, SUM(p.amount), SUM(p.amount) * d.rebate_rate
  FROM dw.fact_purchases p JOIN dw.dim_supplier d ON d.supplier_id = p.supplier_id
 WHERE p.ordered_on >= DATEADD(quarter, -1, GETDATE()) GROUP BY d.supplier_id, d.name, d.rebate_rate;

-- job: load_deliveries | nightly
INSERT INTO dw.fact_deliveries (drop_date, route_id, order_id, promised_at, arrived_at, fuel_litres)
SELECT CAST(d.promised_at AS date), d.route_id, d.order_id, d.promised_at, d.arrived_at, r.fuel_litres
  FROM stg.drops d JOIN stg.routes r ON r.route_id = d.route_id AND r.route_day = CAST(d.promised_at AS date);

-- job: build_late_drops | nightly
TRUNCATE TABLE mart.late_drops;
INSERT INTO mart.late_drops (drop_date, route_id, late, orders_late)
SELECT f.drop_date, f.route_id, COUNT(*),
       STUFF((SELECT ', ' + x.order_id FROM dw.fact_deliveries x
               WHERE x.route_id = f.route_id AND x.drop_date = f.drop_date AND x.arrived_at > x.promised_at FOR XML PATH('')), 1, 2, '')
  FROM dw.fact_deliveries f WHERE f.arrived_at > f.promised_at GROUP BY f.drop_date, f.route_id;

-- job: build_fuel_by_route | nightly
TRUNCATE TABLE mart.fuel_by_route;
INSERT INTO mart.fuel_by_route (route_id, drop_month, fuel_litres, drops)
SELECT route_id, CONVERT(char(7), drop_date, 120), SUM(fuel_litres), COUNT(*)
  FROM dw.fact_deliveries GROUP BY route_id, CONVERT(char(7), drop_date, 120);

-- job: load_web | nightly
INSERT INTO dw.fact_web (event_day, session_id, page, product_id, customer_id)
SELECT CAST(event_at AS date), session_id, page, product_id, customer_id FROM stg.web_events WITH (NOLOCK);

-- job: build_web_funnel | nightly
TRUNCATE TABLE mart.web_funnel;
INSERT INTO mart.web_funnel (event_day, sessions, baskets, orders)
SELECT event_day, COUNT(DISTINCT session_id), COUNT(DISTINCT CASE WHEN page = 'basket' THEN session_id END),
       COUNT(DISTINCT CASE WHEN page = 'paid' THEN session_id END)
  FROM dw.fact_web GROUP BY event_day;

-- job: build_loyalty_tiers | nightly
TRUNCATE TABLE mart.loyalty_tiers;
INSERT INTO mart.loyalty_tiers (customer_id, tier, points)
SELECT customer_id, CASE WHEN SUM(points) > 5000 THEN 'gold' ELSE 'member' END, SUM(points) FROM stg.loyalty GROUP BY customer_id;

-- view
CREATE VIEW mart.v_sales_week AS
SELECT week, branch, region, SUM(net_amount) AS net_amount, SUM(customers) AS customers FROM mart.sales_by_day GROUP BY week, branch, region;

-- view
CREATE VIEW mart.v_stock_low AS
SELECT s.branch_id, p.name, s.qty_on_hand, s.days_cover
  FROM mart.stock_cover s JOIN dw.dim_product p ON p.product_id = s.product_id WHERE s.days_cover < 5;

-- view
CREATE VIEW mart.v_loyalty_gold AS SELECT customer_id, points FROM mart.loyalty_tiers WHERE tier = 'gold';
