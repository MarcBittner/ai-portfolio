UPDATE fact_wallet_txn AS f
SET amount_cents = s.amount_cents
FROM source_txn s
WHERE f.txn_id = s.txn_id AND f.amount_cents <> s.amount_cents;
