import pg from 'pg'

export type Db = pg.Pool
export type Tx = pg.PoolClient

const SCHEMA = `
DROP TABLE IF EXISTS blocks, events, tokens, owners, listings, bids, stakes, payments, orders;
CREATE TABLE blocks (number int PRIMARY KEY, hash text NOT NULL, parent_hash text NOT NULL);
CREATE TABLE events (
  tx_hash text NOT NULL, log_index int NOT NULL, block_number int NOT NULL,
  name text NOT NULL, key text NOT NULL, args jsonb NOT NULL,
  PRIMARY KEY (tx_hash, log_index));
CREATE INDEX events_block ON events (block_number);
CREATE INDEX events_key ON events (key, block_number, log_index);

CREATE TABLE tokens (token_id int PRIMARY KEY, name text NOT NULL, collection text NOT NULL, rarity text NOT NULL, uri text NOT NULL);
CREATE TABLE owners (token_id int PRIMARY KEY, owner text NOT NULL);
CREATE TABLE listings (listing_id int PRIMARY KEY, token_id int NOT NULL, seller text NOT NULL, price numeric(78,0) NOT NULL, status text NOT NULL);
CREATE INDEX listings_browse ON listings (status, price);
CREATE INDEX listings_token ON listings (token_id);
CREATE TABLE bids (tx_hash text, log_index int, listing_id int NOT NULL, token_id int NOT NULL, bidder text NOT NULL, amount numeric(78,0) NOT NULL, PRIMARY KEY (tx_hash, log_index));
CREATE TABLE stakes (token_id int PRIMARY KEY, owner text NOT NULL);
CREATE TABLE payments (tx_hash text, log_index int, order_id int NOT NULL, buyer text NOT NULL, amount numeric(78,0) NOT NULL, block_number int NOT NULL, PRIMARY KEY (tx_hash, log_index));

CREATE TABLE orders (order_id serial PRIMARY KEY, item text NOT NULL, amount_due numeric(78,0) NOT NULL, shipped boolean NOT NULL DEFAULT false);
`

export async function openDb(url: string): Promise<Db> {
  const db = new pg.Pool({ connectionString: url, max: 6 })
  await resetSchema(db)
  return db
}

export const resetSchema = (db: Db) => db.query(SCHEMA)

export async function transaction<T>(db: Db, work: (tx: Tx) => Promise<T>): Promise<T> {
  const tx = await db.connect()
  try {
    await tx.query('BEGIN')
    const out = await work(tx)
    await tx.query('COMMIT')
    return out
  } catch (e) {
    await tx.query('ROLLBACK')
    throw e
  } finally {
    tx.release()
  }
}
