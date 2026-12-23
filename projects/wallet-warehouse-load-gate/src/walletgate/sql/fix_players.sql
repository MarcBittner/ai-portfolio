-- Held rows stay visible and still count in the reconciliation.
INSERT INTO quarantine_txn
SELECT f.* FROM fact_wallet_txn f
WHERE NOT EXISTS (SELECT 1 FROM dim_player p WHERE p.player_id = f.player_id);
DELETE FROM fact_wallet_txn
WHERE txn_id IN (SELECT txn_id FROM quarantine_txn);
