CREATE TABLE source_txn (txn_id VARCHAR, feed VARCHAR, property VARCHAR, player_id VARCHAR, kind VARCHAR, amount_cents BIGINT, minute INTEGER);
CREATE TABLE landing_txn AS SELECT * FROM source_txn;
CREATE TABLE fact_wallet_txn AS SELECT * FROM source_txn;
CREATE TABLE quarantine_txn AS SELECT * FROM source_txn;
CREATE TABLE dim_player (player_id VARCHAR);
