-- A made-up shop's SQL Server warehouse, written for this demo.
CREATE TABLE stg.sales_line (
    sale_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    store_code NVARCHAR(10),
    product_code NVARCHAR(20),
    customer_code NVARCHAR(20),
    promo_code NVARCHAR(10),
    sold_at DATETIME,
    qty INT,
    amount MONEY
);
GO
CREATE TABLE stg.returns (
    return_id BIGINT NOT NULL,
    sale_id BIGINT,
    product_code NVARCHAR(20),
    returned_at DATETIME,
    qty INT,
    refund MONEY,
    reason NVARCHAR(200)
);
GO
CREATE TABLE stg.product (
    product_code NVARCHAR(20) NOT NULL,
    product_name NVARCHAR(120),
    category NVARCHAR(40),
    supplier_code NVARCHAR(10),
    list_price SMALLMONEY
);
GO
CREATE TABLE stg.store (
    store_code NVARCHAR(10) NOT NULL,
    store_name NVARCHAR(80),
    region NVARCHAR(30),
    opened_on DATE
);
GO
CREATE TABLE stg.customer (
    customer_code NVARCHAR(20) NOT NULL,
    full_name NVARCHAR(120),
    email NVARCHAR(200),
    postcode NVARCHAR(10),
    joined_on DATETIME
);
GO
CREATE TABLE stg.inventory (
    store_code NVARCHAR(10),
    product_code NVARCHAR(20),
    on_hand INT,
    counted_at DATETIME
);
GO
CREATE TABLE stg.supplier (
    supplier_code NVARCHAR(10) NOT NULL,
    supplier_name NVARCHAR(100),
    lead_days TINYINT
);
GO
CREATE TABLE stg.promotion (
    promo_code NVARCHAR(10) NOT NULL,
    promo_name NVARCHAR(80),
    starts_on DATE,
    ends_on DATE,
    discount DECIMAL(5,2)
);
GO
CREATE TABLE dw.dim_date (
    date_key INT NOT NULL,
    calendar_date DATE,
    month_no TINYINT,
    year_no SMALLINT,
    is_weekend BIT
);
GO
CREATE TABLE dw.dim_supplier (
    supplier_key INT IDENTITY(1,1) NOT NULL,
    supplier_code NVARCHAR(10),
    supplier_name NVARCHAR(100),
    lead_days TINYINT
);
GO
CREATE TABLE dw.dim_product (
    product_key INT IDENTITY(1,1) NOT NULL,
    product_code NVARCHAR(20),
    product_name NVARCHAR(120),
    category NVARCHAR(40),
    supplier_key INT,
    list_price SMALLMONEY,
    updated_at DATETIME DEFAULT GETDATE()
);
GO
CREATE TABLE dw.dim_store (
    store_key INT IDENTITY(1,1) NOT NULL,
    store_code NVARCHAR(10),
    store_name NVARCHAR(80),
    region NVARCHAR(30),
    opened_on DATE
);
GO
CREATE TABLE dw.dim_customer (
    customer_key INT IDENTITY(1,1) NOT NULL,
    customer_code NVARCHAR(20),
    full_name NVARCHAR(120),
    email NVARCHAR(200),
    postcode NVARCHAR(10),
    valid_from DATETIME,
    valid_to DATETIME
);
GO
CREATE TABLE dw.dim_promotion (
    promo_key INT IDENTITY(1,1) NOT NULL,
    promo_code NVARCHAR(10),
    promo_name NVARCHAR(80),
    starts_on DATE,
    ends_on DATE,
    discount DECIMAL(5,2)
);
GO
CREATE TABLE dw.fact_sales (
    date_key INT,
    store_key INT,
    product_key INT,
    customer_key INT,
    promo_key INT,
    sale_id BIGINT,
    qty INT,
    amount MONEY
);
GO
CREATE TABLE dw.fact_returns (
    date_key INT,
    product_key INT,
    sale_id BIGINT,
    qty INT,
    refund MONEY
);
GO
CREATE TABLE dw.fact_inventory (
    date_key INT,
    store_key INT,
    product_key INT,
    on_hand INT
);
GO
CREATE TABLE etl.load_log (
    run_id INT IDENTITY(1,1) NOT NULL,
    job NVARCHAR(60),
    rows_loaded INT,
    run_at DATETIME DEFAULT GETDATE()
);
GO
CREATE PROCEDURE etl.load_dim_date
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @d DATE = '2020-01-01';
    WHILE @d <= DATEADD(YEAR, 1, GETDATE())
    BEGIN
        INSERT INTO dw.dim_date (date_key, calendar_date, month_no, year_no, is_weekend)
        VALUES (CONVERT(INT, CONVERT(CHAR(8), @d, 112)), @d, MONTH(@d), YEAR(@d), IIF(DATEPART(WEEKDAY, @d) IN (1, 7), 1, 0));
        SET @d = DATEADD(DAY, 1, @d);
    END;
END;
GO
CREATE PROCEDURE etl.load_dim_supplier
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO dw.dim_supplier (supplier_code, supplier_name, lead_days)
    SELECT s.supplier_code, LTRIM(RTRIM(s.supplier_name)), ISNULL(s.lead_days, 14)
    FROM stg.supplier AS s
    WHERE NOT EXISTS (SELECT 1 FROM dw.dim_supplier AS d WHERE d.supplier_code = s.supplier_code);
END;
GO
CREATE PROCEDURE etl.load_dim_product
AS
BEGIN
    SET NOCOUNT ON;
    MERGE dw.dim_product AS t
    USING (
        SELECT p.product_code, p.product_name, p.category, s.supplier_key, p.list_price
        FROM stg.product AS p
        LEFT JOIN dw.dim_supplier AS s ON s.supplier_code = p.supplier_code
    ) AS src
    ON t.product_code = src.product_code
    WHEN MATCHED THEN UPDATE SET t.product_name = src.product_name, t.category = src.category,
        t.supplier_key = src.supplier_key, t.list_price = src.list_price, t.updated_at = GETDATE()
    WHEN NOT MATCHED THEN INSERT (product_code, product_name, category, supplier_key, list_price)
        VALUES (src.product_code, src.product_name, src.category, src.supplier_key, src.list_price);
END;
GO
CREATE PROCEDURE etl.load_dim_store
AS
BEGIN
    SET NOCOUNT ON;
    MERGE dw.dim_store AS t
    USING stg.store AS src
    ON t.store_code = src.store_code
    WHEN MATCHED THEN UPDATE SET t.store_name = src.store_name, t.region = ISNULL(src.region, 'Unknown')
    WHEN NOT MATCHED THEN INSERT (store_code, store_name, region, opened_on)
        VALUES (src.store_code, src.store_name, ISNULL(src.region, 'Unknown'), src.opened_on);
END;
GO
CREATE PROCEDURE etl.load_dim_promotion
AS
BEGIN
    SET NOCOUNT ON;
    DELETE FROM dw.dim_promotion WHERE ends_on >= CAST(GETDATE() AS DATE);
    INSERT INTO dw.dim_promotion (promo_code, promo_name, starts_on, ends_on, discount)
    SELECT promo_code, promo_name, starts_on, ends_on, ISNULL(discount, 0)
    FROM stg.promotion
    WHERE ends_on >= CAST(GETDATE() AS DATE);
END;
GO
CREATE PROCEDURE etl.load_dim_customer
AS
BEGIN
    SET NOCOUNT ON;
    SELECT customer_code, full_name, LOWER(email) AS email, postcode
    INTO #changed
    FROM stg.customer
    WHERE joined_on >= DATEADD(DAY, -7, GETDATE());
    DECLARE @code NVARCHAR(20);
    DECLARE changed_cursor CURSOR FOR SELECT customer_code FROM #changed;
    OPEN changed_cursor;
    FETCH NEXT FROM changed_cursor INTO @code;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        UPDATE dw.dim_customer SET valid_to = GETDATE() WHERE customer_code = @code AND valid_to IS NULL;
        INSERT INTO dw.dim_customer (customer_code, full_name, email, postcode, valid_from, valid_to)
        SELECT customer_code, full_name, email, postcode, GETDATE(), NULL FROM #changed WHERE customer_code = @code;
        FETCH NEXT FROM changed_cursor INTO @code;
    END;
    CLOSE changed_cursor;
    DEALLOCATE changed_cursor;
END;
GO
CREATE PROCEDURE etl.load_fact_sales
AS
BEGIN
    SET NOCOUNT ON;
    SELECT l.sale_id, l.store_code, l.product_code, l.customer_code, l.promo_code, l.sold_at, l.qty, l.amount
    INTO #new_lines
    FROM stg.sales_line AS l
    WHERE l.sold_at >= DATEADD(DAY, -1, CAST(GETDATE() AS DATE));
    BEGIN TRANSACTION;
    INSERT INTO dw.fact_sales (date_key, store_key, product_key, customer_key, promo_key, sale_id, qty, amount)
    SELECT d.date_key, s.store_key, p.product_key, c.customer_key, m.promo_key, n.sale_id, n.qty, n.amount
    FROM #new_lines AS n
    JOIN dw.dim_date AS d ON d.calendar_date = CAST(n.sold_at AS DATE)
    JOIN dw.dim_store AS s ON s.store_code = n.store_code
    JOIN dw.dim_product AS p ON p.product_code = n.product_code
    LEFT JOIN dw.dim_customer AS c ON c.customer_code = n.customer_code AND c.valid_to IS NULL
    LEFT JOIN dw.dim_promotion AS m ON m.promo_code = n.promo_code;
    INSERT INTO etl.load_log (job, rows_loaded) VALUES ('fact_sales', @@ROWCOUNT);
    COMMIT TRANSACTION;
END;
GO
CREATE PROCEDURE etl.load_fact_returns
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO dw.fact_returns (date_key, product_key, sale_id, qty, refund)
    SELECT d.date_key, p.product_key, r.sale_id, r.qty, r.refund
    FROM stg.returns AS r
    JOIN dw.dim_date AS d ON d.calendar_date = CAST(r.returned_at AS DATE)
    JOIN dw.dim_product AS p ON p.product_code = r.product_code
    WHERE NOT EXISTS (SELECT 1 FROM dw.fact_returns AS f WHERE f.sale_id = r.sale_id);
END;
GO
CREATE PROCEDURE etl.load_fact_inventory
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @store NVARCHAR(10), @key INT;
    DECLARE store_cursor CURSOR FOR SELECT store_code, store_key FROM dw.dim_store;
    OPEN store_cursor;
    FETCH NEXT FROM store_cursor INTO @store, @key;
    WHILE @@FETCH_STATUS = 0
    BEGIN
        INSERT INTO dw.fact_inventory (date_key, store_key, product_key, on_hand)
        SELECT CONVERT(INT, CONVERT(CHAR(8), GETDATE(), 112)), @key, p.product_key, i.on_hand
        FROM stg.inventory AS i JOIN dw.dim_product AS p ON p.product_code = i.product_code
        WHERE i.store_code = @store;
        FETCH NEXT FROM store_cursor INTO @store, @key;
    END;
    CLOSE store_cursor;
    DEALLOCATE store_cursor;
END;
GO
CREATE PROCEDURE etl.purge_old_stock
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @sql NVARCHAR(MAX);
    SET @sql = N'DELETE FROM dw.fact_inventory WHERE date_key < ' + CONVERT(NVARCHAR(8), DATEADD(YEAR, -2, GETDATE()), 112);
    EXEC sp_executesql @sql;
END;
GO
CREATE PROCEDURE etl.close_month
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @table NVARCHAR(128) = N'dw.sales_' + FORMAT(DATEADD(MONTH, -1, GETDATE()), 'yyyyMM');
    DECLARE @sql NVARCHAR(MAX) = N'SELECT * INTO ' + @table + N' FROM dw.fact_sales WHERE date_key / 100 = ' + FORMAT(DATEADD(MONTH, -1, GETDATE()), 'yyyyMM');
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC sp_executesql @sql;
        INSERT INTO etl.load_log (job, rows_loaded) VALUES ('close_month', @@ROWCOUNT);
        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
GO
CREATE VIEW mart.daily_sales
AS
SELECT d.calendar_date, s.region, SUM(f.amount) AS sales, ISNULL(SUM(f.qty), 0) AS units
FROM dw.fact_sales AS f WITH (NOLOCK)
JOIN dw.dim_date AS d ON d.date_key = f.date_key
JOIN dw.dim_store AS s ON s.store_key = f.store_key
WHERE d.calendar_date >= DATEADD(DAY, -90, GETDATE())
GROUP BY d.calendar_date, s.region;
GO
CREATE VIEW mart.top_products
AS
SELECT TOP 20 p.product_name, p.category, SUM(f.amount) AS sales
FROM dw.fact_sales AS f
JOIN dw.dim_product AS p ON p.product_key = f.product_key
GROUP BY p.product_name, p.category
ORDER BY SUM(f.amount) DESC;
GO
CREATE VIEW mart.customer_value
AS
SELECT c.customer_code, ISNULL(c.full_name, 'No name') AS full_name, SUM(f.amount) AS lifetime_value,
    DATEDIFF(DAY, MAX(d.calendar_date), GETDATE()) AS days_since_last
FROM dw.dim_customer AS c
JOIN dw.fact_sales AS f ON f.customer_key = c.customer_key
JOIN dw.dim_date AS d ON d.date_key = f.date_key
GROUP BY c.customer_code, c.full_name;
GO
CREATE VIEW mart.return_rate
AS
SELECT p.category, ISNULL(SUM(r.qty), 0) * 1.0 / NULLIF(SUM(f.qty), 0) AS return_rate
FROM dw.dim_product AS p
JOIN dw.fact_sales AS f ON f.product_key = p.product_key
LEFT JOIN dw.fact_returns AS r ON r.sale_id = f.sale_id AND r.product_key = f.product_key
GROUP BY p.category;
GO
CREATE VIEW mart.low_stock
AS
SELECT s.store_name, p.product_name, i.on_hand, x.lead_days
FROM dw.fact_inventory AS i
JOIN dw.dim_store AS s ON s.store_key = i.store_key
JOIN dw.dim_product AS p ON p.product_key = i.product_key
JOIN dw.dim_supplier AS x ON x.supplier_key = p.supplier_key
WHERE i.on_hand < IIF(x.lead_days > 14, 40, 15);
GO
CREATE VIEW mart.supplier_sales
AS
SELECT x.supplier_name, COUNT(DISTINCT p.product_key) AS products, SUM(f.amount) AS sales
FROM dw.dim_supplier AS x
JOIN dw.dim_product AS p ON p.supplier_key = x.supplier_key
JOIN dw.fact_sales AS f ON f.product_key = p.product_key
GROUP BY x.supplier_name;
GO
CREATE VIEW mart.promotion_lift
AS
SELECT m.promo_name, m.discount, AVG(f.amount) AS average_line, COUNT(*) AS lines
FROM dw.fact_sales AS f
JOIN dw.dim_promotion AS m ON m.promo_key = f.promo_key
GROUP BY m.promo_name, m.discount;
GO
CREATE VIEW mart.last_sale_per_store
AS
SELECT s.store_name, l.sale_id, l.amount
FROM dw.dim_store AS s
CROSS APPLY (SELECT TOP 1 f.sale_id, f.amount FROM dw.fact_sales AS f WHERE f.store_key = s.store_key ORDER BY f.date_key DESC, f.sale_id DESC) AS l;
GO
CREATE VIEW mart.sales_by_year
AS
SELECT region, [2025] AS sales_2025, [2026] AS sales_2026
FROM (SELECT s.region, d.year_no, f.amount
      FROM dw.fact_sales AS f
      JOIN dw.dim_date AS d ON d.date_key = f.date_key
      JOIN dw.dim_store AS s ON s.store_key = f.store_key) AS src
PIVOT (SUM(amount) FOR year_no IN ([2025], [2026])) AS p;
GO
CREATE VIEW mart.store_scorecard
AS
SELECT d.region, SUM(d.sales) AS sales, SUM(d.units) AS units, COUNT(l.store_name) AS low_stock_lines
FROM mart.daily_sales AS d
LEFT JOIN dw.dim_store AS s ON s.region = d.region
LEFT JOIN mart.low_stock AS l ON l.store_name = s.store_name
GROUP BY d.region;
GO
CREATE VIEW mart.board_summary
AS
SELECT c.region, c.sales, c.units, y.sales_2025, y.sales_2026, CONVERT(VARCHAR(10), GETDATE(), 23) AS as_of
FROM mart.store_scorecard AS c
JOIN mart.sales_by_year AS y ON y.region = c.region;
GO
