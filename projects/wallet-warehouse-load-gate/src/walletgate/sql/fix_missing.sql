INSERT INTO fact_wallet_txn
SELECT s.*
FROM source_txn s
WHERE NOT EXISTS (SELECT 1 FROM fact_wallet_txn f WHERE f.txn_id = s.txn_id)
  AND NOT EXISTS (SELECT 1 FROM quarantine_txn q WHERE q.txn_id = s.txn_id);
