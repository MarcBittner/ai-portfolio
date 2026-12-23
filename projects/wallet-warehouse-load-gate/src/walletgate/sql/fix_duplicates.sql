CREATE OR REPLACE TEMP TABLE keep AS
SELECT * FROM fact_wallet_txn
QUALIFY row_number() OVER (PARTITION BY txn_id ORDER BY minute) = 1;
DELETE FROM fact_wallet_txn;
INSERT INTO fact_wallet_txn SELECT * FROM keep;
