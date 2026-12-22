import pg from "pg";
import { newKeyPair } from "./pass";

const SCHEMA = `
CREATE TABLE IF NOT EXISTS keys (one boolean PRIMARY KEY DEFAULT true, private jsonb NOT NULL, public jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS night (
  id text PRIMARY KEY, capacity int NOT NULL, sold int NOT NULL DEFAULT 0, created timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS purchase (
  night text NOT NULL REFERENCES night ON DELETE CASCADE, key text NOT NULL, pass_id text, PRIMARY KEY (night, key));
CREATE TABLE IF NOT EXISTS pass (
  id text PRIMARY KEY, night text NOT NULL REFERENCES night ON DELETE CASCADE, guest text NOT NULL, token text NOT NULL);
CREATE TABLE IF NOT EXISTS entry (
  night text NOT NULL REFERENCES night ON DELETE CASCADE, pass_id text NOT NULL, door text NOT NULL,
  scanned_at timestamptz NOT NULL, offline boolean NOT NULL, PRIMARY KEY (pass_id, door));
`;

type Db = { pool: pg.Pool; keys: { privateKey: JsonWebKey; publicKey: JsonWebKey } };

async function open(): Promise<Db> {
  const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 8 });
  const client = await pool.connect();
  try {
    await client.query("SELECT pg_advisory_lock(7411)");
    await client.query(SCHEMA);
    const fresh = await newKeyPair();
    await client.query("INSERT INTO keys (private, public) VALUES ($1, $2) ON CONFLICT DO NOTHING", [
      fresh.privateKey,
      fresh.publicKey,
    ]);
    const { rows } = await client.query("SELECT private, public FROM keys");
    await client.query("SELECT pg_advisory_unlock(7411)");
    return { pool, keys: { privateKey: rows[0].private, publicKey: rows[0].public } };
  } finally {
    client.release();
  }
}

const g = globalThis as unknown as { db?: Promise<Db> };

export function db(): Promise<Db> {
  g.db ??= open().catch((e) => {
    g.db = undefined;
    throw e;
  });
  return g.db;
}
