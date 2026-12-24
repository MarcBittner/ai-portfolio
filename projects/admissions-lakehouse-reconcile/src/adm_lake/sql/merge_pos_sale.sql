MERGE INTO silver.pos_sale AS t
USING (
    SELECT sale_id, site, business_date, category, amount, row_version
    FROM (
        SELECT *, ROW_NUMBER() OVER (PARTITION BY sale_id ORDER BY row_version DESC) AS newest
        FROM bronze.pos_sale WHERE run_id = $run_id
    ) WHERE newest = 1
) AS s
ON t.sale_id = s.sale_id
WHEN MATCHED AND s.row_version > t.row_version THEN UPDATE
WHEN NOT MATCHED THEN INSERT
