WITH s AS (SELECT feed, count(*) AS n, sum(amount_cents) AS cents FROM source_txn GROUP BY feed),
     f AS (SELECT feed, count(*) AS n, sum(amount_cents) AS cents FROM fact_wallet_txn GROUP BY feed),
     q AS (SELECT feed, count(*) AS n, sum(amount_cents) AS cents FROM quarantine_txn GROUP BY feed)
SELECT s.feed,
       s.n AS source_rows, s.cents AS source_cents,
       coalesce(f.n, 0) AS warehouse_rows, coalesce(f.cents, 0) AS warehouse_cents,
       coalesce(q.n, 0) AS held_rows, coalesce(q.cents, 0) AS held_cents
FROM s LEFT JOIN f USING (feed) LEFT JOIN q USING (feed)
ORDER BY s.feed;
