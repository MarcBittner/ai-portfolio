SELECT s.feed, s.txn_id, s.property, s.amount_cents
FROM source_txn s
WHERE NOT EXISTS (SELECT 1 FROM fact_wallet_txn f WHERE f.txn_id = s.txn_id)
  AND NOT EXISTS (SELECT 1 FROM quarantine_txn q WHERE q.txn_id = s.txn_id)
ORDER BY s.txn_id;
