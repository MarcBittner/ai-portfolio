MERGE INTO silver.ticket AS t
USING (
    SELECT ticket_id, site, business_date, guests, amount, row_version
    FROM (
        SELECT *, ROW_NUMBER() OVER (PARTITION BY ticket_id ORDER BY row_version DESC) AS newest
        FROM bronze.ticket WHERE run_id = $run_id
    ) WHERE newest = 1
) AS s
ON t.ticket_id = s.ticket_id
WHEN MATCHED AND s.row_version > t.row_version THEN UPDATE
WHEN NOT MATCHED THEN INSERT
