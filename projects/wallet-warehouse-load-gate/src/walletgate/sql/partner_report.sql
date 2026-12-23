SELECT property,
       count(*) AS transactions,
       count(DISTINCT player_id) AS players,
       coalesce(sum(amount_cents) FILTER (WHERE kind = 'deposit'), 0) AS deposit_cents,
       coalesce(sum(amount_cents) FILTER (WHERE kind = 'play funding'), 0) AS play_cents,
       coalesce(sum(amount_cents) FILTER (WHERE kind = 'withdrawal'), 0) AS withdrawal_cents
FROM fact_wallet_txn
GROUP BY property
ORDER BY property;
