-- Sales system against ledger. The sales report and the warehouse count are inputs of their own,
-- never worked out from the unit rule.
SELECT 'amount' AS part,
       (SELECT coalesce(sum(billed_cents), 0) FROM sales_report) AS sales,
       (SELECT coalesce(sum(debit_cents - credit_cents), 0) FROM journal_line WHERE account = '1100') AS ledger
UNION ALL
SELECT 'units',
       (SELECT coalesce(sum(units_shipped), 0) FROM warehouse_count),
       (SELECT coalesce(sum(units), 0) FROM journal_line WHERE account = '1300')
UNION ALL
SELECT 'orders',
       (SELECT count(*) FROM sales_report),
       (SELECT count(*) FROM (SELECT DISTINCT location, order_id FROM journal_entry));
