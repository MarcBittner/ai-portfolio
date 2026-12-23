SELECT DISTINCT f.feed, f.txn_id, s.amount_cents AS source_cents, f.amount_cents AS warehouse_cents
FROM fact_wallet_txn f
JOIN source_txn s USING (txn_id)
WHERE f.amount_cents <> s.amount_cents
ORDER BY f.txn_id;
