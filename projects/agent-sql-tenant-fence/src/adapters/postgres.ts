import { randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import type { Duplex } from "node:stream";
import pg from "pg";
import type { Catalog } from "../core/policy.ts";
import { BackendUnavailable, type Caller, type Database, type DbFailure, type Lane, type ProofLanes, type ProofStatements, type Statement } from "../core/ports.ts";
import { CALLERS, onlyFor, sample, type Tables } from "./sample.ts";

const SCHEMA = readFileSync(new URL("./schema.sql", import.meta.url), "utf8");
export const TIME_LIMIT_MS = 1500;
const PROOF_ROWS = 4000;
const BYTE_LIMIT = 2_000_000;
const ident = pg.escapeIdentifier;

class HungUp extends Error {}

/** Problems of the server or the connection are not the query's fault and are reported apart. */
function classify(e: unknown): DbFailure {
  const code = (e as { code?: string }).code ?? "";
  if (/^[0-9A-Z]{5}$/.test(code) && !/^(08|57P|28|3D)/.test(code) && code !== "53300") return { code };
  throw new BackendUnavailable("The database did not answer.");
}

export class Postgres implements Database {
  private readonly owner: pg.Pool;
  private agent!: pg.Pool;
  private proofReader!: pg.Pool;
  private installing: Promise<void> | null = null;
  private seededOn = "";
  private known = new Map<string, string[]>();
  private cat: Catalog = { tables: {} };
  private readonly url: string;

  private constructor(url: string) {
    this.url = url;
    this.owner = this.pool({ connectionString: url }, 1);
  }

  static async open(url: string): Promise<Postgres> {
    const db = new Postgres(url);
    await db.reset();
    return db;
  }

  private pool(where: pg.PoolConfig, max: number): pg.Pool {
    const pool = new pg.Pool({
      ...where, max, idleTimeoutMillis: 30_000, connectionTimeoutMillis: 4000,
      types: { getTypeParser: () => (v: string | Buffer) => v } as never,
    });
    pool.on("error", () => {});
    // A connection that breaks while in use must fail its query, not the process.
    pool.on("connect", (client) => client.on("error", () => {}));
    return pool;
  }

  async close(): Promise<void> {
    await Promise.all([this.owner, this.agent, this.proofReader].map((p) => p?.end()));
  }

  /** No visitor can change a row, so the tables are only rebuilt when their dates have gone stale. */
  reset(): Promise<void> {
    if (this.seededOn === new Date().toISOString().slice(0, 10)) return Promise.resolve();
    return (this.installing ??= this.install().finally(() => (this.installing = null)));
  }

  private async install(): Promise<void> {
    const now = new Date();
    const tables = sample(now);
    const password = randomBytes(18).toString("hex");
    const c = await this.owner.connect().catch(() => {
      throw new BackendUnavailable("The database did not answer.");
    });
    try {
      await c.query("BEGIN");
      for (const role of ["agent_reader", "proof_reader"]) {
        if (!(await c.query("SELECT 1 FROM pg_roles WHERE rolname = $1", [role])).rowCount) await c.query(`CREATE ROLE ${role}`);
        if (!this.agent) await c.query(`ALTER ROLE ${role} LOGIN PASSWORD '${password}' NOSUPERUSER NOBYPASSRLS`);
        for (const [k, v] of Object.entries({
          log_min_error_statement: "panic", default_transaction_read_only: "on", statement_timeout: String(TIME_LIMIT_MS), idle_in_transaction_session_timeout: "15000",
          search_path: "", work_mem: "2MB", temp_file_limit: "32MB", timezone: "UTC", jit: "off", max_parallel_workers_per_gather: "0",
        }))
          await c.query(`ALTER ROLE ${role} SET ${k} = '${v}'`);
      }
      await c.query(SCHEMA);
      await this.fill(c, "ledger", tables);
      for (const caller of CALLERS) {
        const twin = ident(caller.twin);
        await c.query(`DROP SCHEMA IF EXISTS ${twin} CASCADE; CREATE SCHEMA ${twin}; GRANT USAGE ON SCHEMA ${twin} TO proof_reader`);
        const own = onlyFor(caller, tables);
        for (const t of Object.keys(own)) await c.query(`CREATE TABLE ${twin}.${ident(t)} (LIKE ledger.${ident(t)})`);
        await this.fill(c, caller.twin, own);
        await c.query(`GRANT SELECT ON ALL TABLES IN SCHEMA ${twin} TO proof_reader`);
      }
      await c.query("COMMIT");
      await c.query("ANALYZE");
      this.cat = await this.readCatalog(c);
      this.known = new Map();
      const businesses = new Set(tables.merchants!.map((m) => m.legal_name));
      for (const [t, column] of [["payouts", "account_holder"], ["payouts", "bank_account"], ["payers", "phone"], ["payers", "full_name"], ["payers", "email"]] as const)
        for (const row of tables[t]!)
          if (row[column] && !businesses.has(row[column])) {
            const value = String(row[column]).toLowerCase();
            this.known.set(value, [...new Set([...(this.known.get(value) ?? []), `${t}.${column}`])]);
          }
    } catch (e) {
      await c.query("ROLLBACK").catch(() => {});
      throw e;
    } finally {
      c.release();
    }
    if (!this.agent) {
      const { host, port, database, ssl } = new pg.Client(this.url);
      const as = (user: string): pg.PoolConfig => ({ host, port, user, password, ssl, ...(database ? { database } : {}) });
      this.agent = this.pool(as("agent_reader"), 2);
      this.proofReader = this.pool(as("proof_reader"), 2);
    }
    this.seededOn = now.toISOString().slice(0, 10);
  }

  private async fill(c: pg.PoolClient, schema: string, tables: Tables): Promise<void> {
    for (const [name, rows] of Object.entries(tables)) {
      const t = `${ident(schema)}.${ident(name)}`;
      await c.query(`INSERT INTO ${t} SELECT * FROM jsonb_populate_recordset(NULL::${t}, $1::jsonb)`, [JSON.stringify(rows)]);
    }
  }

  private async readCatalog(c: pg.PoolClient): Promise<Catalog> {
    const cols = await c.query<{ t: string; c: string; type: string; readable: string }>(
      `SELECT r.relname AS t, a.attname AS c, format_type(a.atttypid, NULL) AS type, has_column_privilege('agent_reader', r.oid, a.attnum, 'SELECT') AS readable
       FROM pg_class r JOIN pg_attribute a ON a.attrelid = r.oid
       WHERE r.relnamespace = 'ledger'::regnamespace AND r.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped ORDER BY r.oid, a.attnum`,
    );
    const keys = await c.query<{ t: string; c: string; target: string }>(
      `SELECT k.conrelid::regclass::text AS t, a.attname AS c, r.relname AS target FROM pg_constraint k
       JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = k.conkey[1] JOIN pg_class r ON r.oid = k.confrelid
       WHERE k.contype = 'f' AND k.connamespace = 'ledger'::regnamespace`,
    );
    const tables: Catalog["tables"] = {};
    for (const r of cols.rows) (tables[r.t] ??= { columns: {}, foreignKeys: [] }).columns[r.c] = { type: r.type, readable: r.readable === "t" };
    for (const k of keys.rows) tables[k.t.replace("ledger.", "")]!.foreignKeys.push({ column: k.c, table: k.target });
    return { tables };
  }

  async catalog(): Promise<Catalog> {
    await this.installing;
    return this.cat;
  }

  async knownPersonalData(): Promise<Map<string, string[]>> {
    await this.installing;
    return this.known;
  }

  private async session<T>(pool: pg.Pool, begin: string, work: (c: pg.PoolClient) => Promise<T>): Promise<T> {
    await this.installing;
    const c = await pool.connect().catch(() => {
      throw new BackendUnavailable("The database did not answer.");
    });
    let broken = false;
    try {
      await c.query(begin);
      return await work(c);
    } catch (e) {
      if (e instanceof HungUp) {
        broken = true;
        return { code: "TOOBIG" } as never;
      }
      if (e instanceof BackendUnavailable) {
        broken = true;
        throw e;
      }
      return classify(e) as never;
    } finally {
      await c.query("ROLLBACK").catch(() => (broken = true));
      c.release(broken);
    }
  }

  private asAgent<T>(caller: Caller, work: (c: pg.PoolClient) => Promise<T>): Promise<T> {
    return this.session(this.agent, "BEGIN READ ONLY", async (c) => {
      await c.query("SELECT set_config('app.platform_id', $1, true), set_config('app.merchant_ids', $2, true)", [
        String(caller.platformId),
        caller.merchantIds ? caller.merchantIds.join(",") : "*",
      ]);
      return work(c);
    });
  }

  /** Counts bytes on the wire and hangs up past the limit. Checking finished rows would be too late: one row can be huge. */
  private async fetch(c: pg.PoolClient, s: Statement, max: number): Promise<Lane> {
    await c.query(`DECLARE answer NO SCROLL CURSOR FOR ${s.sql}`, s.params);
    const { stream } = (c as unknown as { connection: { stream: Duplex } }).connection;
    let bytes = 0;
    const count = (chunk: Buffer) => {
      bytes += chunk.length;
      if (bytes > BYTE_LIMIT) stream.destroy();
    };
    stream.on("data", count);
    try {
      const all = await c.query({ text: `FETCH ${max + 1} FROM answer`, rowMode: "array" });
      await c.query("CLOSE answer");
      const rows = all.rows as (string | null)[][];
      return { columns: all.fields.map((f) => f.name), rows: rows.slice(0, max), more: rows.length > max };
    } catch (e) {
      if (bytes > BYTE_LIMIT) throw new HungUp();
      throw e;
    } finally {
      stream.off("data", count);
    }
  }

  private async plan(c: pg.PoolClient, s: Statement): Promise<number> {
    const r = await c.query(`EXPLAIN (FORMAT JSON) ${s.sql}`, s.params);
    return (JSON.parse(r.rows[0]["QUERY PLAN"]) as { Plan: { "Total Cost": number } }[])[0]!.Plan["Total Cost"];
  }

  /** Planned without row security: its conditions repeat the fence, and the planner would count them twice and guess far too low. */
  cost(s: Statement): Promise<number | DbFailure> {
    return this.session(this.proofReader, "BEGIN READ ONLY", (c) => this.plan(c, s));
  }

  answer(s: Statement, caller: Caller, maxRows: number): Promise<Lane> {
    return this.asAgent(caller, (c) => this.fetch(c, s, maxRows));
  }

  proof(s: ProofStatements, caller: Caller, maxCost: number): Promise<ProofLanes> {
    return this.session(this.proofReader, "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY", async (c) => {
      let hungUp = false;
      const lane = async (statement: Statement, schema: string): Promise<Lane> => {
        if (hungUp) return { code: "TOOBIG" };
        await c.query("SAVEPOINT lane");
        try {
          await c.query("SELECT set_config('search_path', $1, true)", [schema]);
          if ((await this.plan(c, statement)) > maxCost) return { code: "COST" };
          const rows = await this.fetch(c, statement, PROOF_ROWS);
          return rows;
        } catch (e) {
          if (e instanceof HungUp) {
            hungUp = true;
            return { code: "TOOBIG" };
          }
          const failure = classify(e);
          await c.query("ROLLBACK TO lane");
          return failure;
        }
      };
      return {
        fenced: await lane(s.fenced, ""),
        twin: await lane(s.twin, ""),
        ...(s.written ? { written: { all: await lane(s.written.all, "ledger"), twin: await lane(s.written.unlimited, caller.twin) } } : {}),
      };
    });
  }
}
