-- Warehouse feed. The connector runs this each hour and sends the result to the 3PL.
SELECT t.id, t.tranid, t.shipdate, tl.location
FROM transaction t
JOIN transactionline tl ON tl.transaction = t.id AND tl.mainline = 'T'
WHERE t.type = 'SalesOrd'
  AND tl.location IN (12, 14)
  AND t.status = 'SalesOrd:B'
  AND t.voided = 'F'
ORDER BY t.shipdate
