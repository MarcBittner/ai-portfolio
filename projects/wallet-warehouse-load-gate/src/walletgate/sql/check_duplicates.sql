SELECT feed, txn_id, count(*) AS copies, sum(amount_cents) AS total_cents
FROM fact_wallet_txn
GROUP BY feed, txn_id
HAVING count(*) > 1
ORDER BY txn_id;
