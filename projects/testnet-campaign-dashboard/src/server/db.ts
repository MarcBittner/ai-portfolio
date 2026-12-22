import pg from 'pg'

export type Db = pg.Pool

export async function openDb(url: string): Promise<Db> {
  const db = new pg.Pool({ connectionString: url, max: 6 })
  // The chain starts empty on every boot, so whatever was indexed before is stale.
  await db.query(`
    DROP TABLE IF EXISTS events, blocks, wallets, nonces;
    CREATE TABLE wallets (address text PRIMARY KEY, sample boolean NOT NULL, joined timestamptz NOT NULL DEFAULT now());
    CREATE TABLE nonces (address text PRIMARY KEY, nonce text NOT NULL);
    CREATE TABLE blocks (number bigint PRIMARY KEY, hash text NOT NULL);
    CREATE TABLE events (
      tx_hash text NOT NULL, log_index int NOT NULL, block_number bigint NOT NULL,
      wallet text NOT NULL, kind text NOT NULL, amount bigint NOT NULL,
      PRIMARY KEY (tx_hash, log_index));
    CREATE INDEX events_wallet ON events (wallet);
  `)
  return db
}
