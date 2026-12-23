-- Keyed on txn_id, so running it twice changes nothing.
INSERT INTO fact_wallet_txn
SELECT DISTINCT l.*
FROM landing_txn l
WHERE NOT EXISTS (SELECT 1 FROM fact_wallet_txn f WHERE f.txn_id = l.txn_id)
  AND NOT EXISTS (SELECT 1 FROM quarantine_txn q WHERE q.txn_id = l.txn_id);
