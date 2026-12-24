import { readFileSync } from "node:fs";
import { join } from "node:path";
import pg from "pg";
import type { Client, Offer, Order, Piece, Purchase, Shop, Wish } from "./turns";

// The columns hold the store's wall clock. Reading them as UTC keeps the server's own time zone out of it.
pg.types.setTypeParser(1114, (value) => new Date(`${value.replace(" ", "T")}Z`));
export const stamp = (d: Date) => d.toISOString().slice(0, 19).replace("T", " ");

export const HERE = 1;
export type Tx = pg.PoolClient;

export function connect(url: string | undefined): pg.Pool {
  const pool = new pg.Pool({ connectionString: url, max: 4, maxUses: 150, options: "-c search_path=callback_desk -c statement_timeout=8000" });
  pool.on("error", (e) => console.error("database connection lost:", e.message));
  return pool;
}

/**
 * Runs the work against the tables of one desk. A change has the desk to itself until it ends, readers share it.
 * Each desk has its own schema, so the rest of the database is left alone. Schema names are never made from user text.
 */
export async function transaction<T>(pool: pg.Pool, schema: string, mode: "read" | "change", work: (tx: Tx) => Promise<T>): Promise<T> {
  const tx = await pool.connect();
  try {
    await tx.query("BEGIN");
    await tx.query(`SELECT pg_advisory_xact_lock${mode === "read" ? "_shared" : ""}(hashtext($1)), set_config('search_path', $1, true)`, [schema]);
    const result = await work(tx);
    await tx.query("COMMIT");
    return result;
  } catch (e) {
    await tx.query("ROLLBACK").catch(() => undefined);
    throw e;
  } finally {
    tx.release();
  }
}

const sql = (file: string) => readFileSync(join(process.env.SQL_DIR ?? "src/server", file), "utf8");

const TABLES = "log, message, offer, stock_event, purchase, wish, client, piece, store, clock".split(", ");

/** Clears the rows and keeps the tables. Building new tables for each visitor would grow the database's own catalogue. */
export async function reset(pool: pg.Pool, schema = "callback_desk"): Promise<void> {
  await transaction(pool, schema, "change", async (tx) => {
    const { rowCount } = await tx.query("SELECT 1 FROM pg_namespace WHERE nspname = $1", [schema]);
    await tx.query(rowCount ? TABLES.map((t) => `DELETE FROM ${t}`).join("; ") : `CREATE SCHEMA ${schema}; ${sql("schema.sql")}`);
    await tx.query(sql("sample.sql"));
  });
}

export async function dropSchemas(pool: pg.Pool, prefix: string): Promise<void> {
  const { rows } = await pool.query<{ nspname: string }>("SELECT nspname FROM pg_namespace WHERE starts_with(nspname, $1)", [prefix]);
  for (const { nspname } of rows) await transaction(pool, nspname, "change", async (tx) => { await tx.query(`DROP SCHEMA IF EXISTS ${nspname} CASCADE`); });
}

export async function readShop(tx: Tx | pg.Pool): Promise<Shop & { store: string; otherStore: string }> {
  const rows = async <T extends pg.QueryResultRow>(text: string, values: unknown[] = []) => (await tx.query<T>(text, values)).rows;
  const [clock] = await rows<{ now: Date; turn_order: Order }>("SELECT now, turn_order FROM clock");
  const stores = await rows<{ id: number; name: string }>("SELECT id, name FROM store");
  const pieces = await rows<Piece & { here: number; there: number }>(`
    SELECT p.sku, p.name, p.size, p.price_cents AS "priceCents", coalesce(h.pieces, 0) AS here,
           greatest(0, coalesce(o.pieces, 0) - (SELECT count(*) FROM offer f WHERE f.sku = p.sku AND f.store_id <> $1 AND f.status IN ('HELD', 'YES')))::int AS there
      FROM piece p
      LEFT JOIN on_hand h ON h.sku = p.sku AND h.store_id = $1
      LEFT JOIN on_hand o ON o.sku = p.sku AND o.store_id <> $1
     ORDER BY p.name, p.size`, [HERE]);
  return {
    now: clock?.now ?? new Date(0), order: clock?.turn_order ?? "ASKED_FIRST",
    store: stores.find((s) => s.id === HERE)?.name ?? "", otherStore: stores.find((s) => s.id !== HERE)?.name ?? "",
    pieces: pieces.map(({ sku, name, size, priceCents }) => ({ sku, name, size, priceCents })),
    onHand: Object.fromEntries(pieces.map((p) => [p.sku, p.here])),
    elsewhere: Object.fromEntries(pieces.map((p) => [p.sku, p.there])),
    clients: await rows<Client>(`
      SELECT c.id, c.name, spend_cents AS "spendCents", texts_ok AS "textsOk", stopped_on AS "stoppedOn", last_text AS "lastText",
             s.name AS "lastTextStore", open_return AS "openReturn"
        FROM client c LEFT JOIN store s ON s.id = c.last_text_store ORDER BY c.id`),
    wishes: await rows<Wish>('SELECT client_id AS "clientId", sku, kind, since, why FROM wish'),
    purchases: await rows<Purchase>('SELECT client_id AS "clientId", sku, at, place FROM purchase'),
    offers: await rows<Offer>('SELECT id, client_id AS "clientId", sku, status, until, arrives, owes_update AS "owesUpdate" FROM offer WHERE store_id = $1 ORDER BY id', [HERE]),
  };
}
