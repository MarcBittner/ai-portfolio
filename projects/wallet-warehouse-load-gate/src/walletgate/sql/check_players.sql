SELECT f.feed, f.txn_id, f.player_id, f.amount_cents
FROM fact_wallet_txn f
WHERE NOT EXISTS (SELECT 1 FROM dim_player p WHERE p.player_id = f.player_id)
ORDER BY f.txn_id;
