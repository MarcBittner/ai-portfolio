import { randomBytes } from "node:crypto";
import { setTimeout as sleep } from "node:timers/promises";
import { DataSource, type QueryRunner } from "typeorm";
import type { Statement } from "./sql-guard.js";
import { InputError, type Who } from "./types.js";

const LEVELS = ["READ UNCOMMITTED", "READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE"] as const;
const OWN_TABLES = `
  CREATE TABLE outside_calls (id serial PRIMARY KEY, request text NOT NULL, name text NOT NULL, key text, body jsonb NOT NULL, UNIQUE (name, key));
  CREATE TABLE answers (id serial PRIMARY KEY, request text NOT NULL, status int NOT NULL, input jsonb, body jsonb);`;

const MAX_ROWS = 200;
const MAX_ROW_BYTES = 1_000_000;

interface Connection {
  runner: QueryRunner;
  pid: number;
  /** Rows and bytes of the query that runs now. */
  got: { rows: number; bytes: number };
  /** Settles when the socket has closed. */
  gone: Promise<void>;
}

/** A small database of its own with one connection for each request, one for the outside world and the rules. */
export class Lane {
  private connections = {} as Record<Who, Connection>;
  private side!: QueryRunner;
  private refill = "";

  private constructor(private admin: DataSource, readonly name: string, private source: DataSource) {}

  static async create(admin: DataSource, url: string, name: string): Promise<Lane> {
    const password = randomBytes(18).toString("hex");
    await admin.query(`CREATE ROLE ${name} LOGIN PASSWORD '${password}' CONNECTION LIMIT 6`);
    await admin.query(`CREATE DATABASE ${name} OWNER ${name}`);
    await admin.query(`REVOKE CONNECT, TEMPORARY ON DATABASE ${name} FROM PUBLIC`);
    for (const setting of ["statement_timeout = '3s'", "deadlock_timeout = '30ms'", "temp_file_limit = '20MB'", "work_mem = '2MB'", "jit = off", "synchronous_commit = off"]) {
      await admin.query(`ALTER ROLE ${name} SET ${setting}`);
    }
    const own = new URL(url);
    own.pathname = `/${name}`;
    own.username = name;
    own.password = password;
    const source = await new DataSource({ type: "postgres", url: own.toString(), poolSize: 4, poolErrorHandler: () => {} }).initialize();
    const lane = new Lane(admin, name, source);
    lane.side = source.createQueryRunner();
    await lane.connect("A");
    await lane.connect("B");
    return lane;
  }

  private async connect(who: Who): Promise<void> {
    const runner = this.source.createQueryRunner();
    const client = await runner.connect();
    client.removeAllListeners?.("notice");
    const got = { rows: 0, bytes: 0 };
    // Hang up in the middle of a flood of rows: the server's memory is shared by all visitors.
    client.connection.on("dataRow", (row: { length: number }) => {
      got.bytes += row.length;
      if (++got.rows > MAX_ROWS || got.bytes > MAX_ROW_BYTES) client.connection.stream.destroy();
    });
    const gone = new Promise<void>((ok) => client.connection.stream.once("close", () => ok()));
    this.connections[who] = { runner, pid: client.processID, got, gone };
  }

  /** A connection the database has dropped would give this visitor's requests errors that are not theirs. */
  private async repair(): Promise<void> {
    if (this.side.isReleased) this.side = this.source.createQueryRunner();
    for (const who of ["A", "B"] as const) if (this.connections[who].runner.isReleased) await this.connect(who);
  }

  /** Builds the reader's tables once; every order then starts again from the same rows. */
  async prepare(setup: Statement[]): Promise<void> {
    await this.repair();
    try {
      await this.side.query(`DROP SCHEMA public CASCADE; CREATE SCHEMA public; ${OWN_TABLES}`);
      const [data, tables] = [setup.filter((s) => /^(Insert|Update)/.test(s.kind)), setup.filter((s) => !/^(Insert|Update)/.test(s.kind))];
      for (const s of setup) await this.side.query(s.sql);
      if (!tables.length) return;
      const rows: { t: string }[] = await this.side.query("SELECT quote_ident(tablename) AS t FROM pg_tables WHERE schemaname = 'public'");
      this.refill = `TRUNCATE ${rows.map((r) => r.t).join(", ")} RESTART IDENTITY CASCADE; ${data.map((s) => s.sql).join(";\n")}`;
    } catch (e) {
      throw new InputError(`Tables and rows: ${(e as Error).message}`);
    }
  }

  async reset(): Promise<void> {
    await this.side.query(this.refill).catch((e) => {
      throw new InputError(`Tables and rows: ${e.message}. Each order writes the rows again, so every INSERT has to fit the finished tables.`);
    });
  }

  async run(who: Who, kind: string, payload: any): Promise<unknown> {
    const { runner, got } = this.connections[who];
    if (kind === "begin") {
      const level = String(payload ?? "READ COMMITTED").toUpperCase();
      if (!(LEVELS as readonly string[]).includes(level)) throw new Error(`unknown isolation level ${payload}`);
      return runner.startTransaction(level as (typeof LEVELS)[number]);
    }
    if (kind === "commit") return runner.commitTransaction();
    if (kind === "rollback") return runner.rollbackTransaction();
    if (kind === "query") {
      got.rows = got.bytes = 0;
      return runner.query(payload.sql, payload.params ?? []).catch((e) => {
        if (got.rows > MAX_ROWS || got.bytes > MAX_ROW_BYTES) throw new InputError("Handler: a query returned more than 200 rows or 1 MB.");
        throw e;
      });
    }
    const body = payload.body ?? {};
    const key = body.key == null ? null : String(body.key);
    // Like a payment provider: the same key gets the first answer back and nothing happens a second time.
    const made = await this.side.query(
      "INSERT INTO outside_calls (request, name, key, body) VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING RETURNING id",
      [who, String(payload.name), key, JSON.stringify(body)],
    );
    if (made.length) return { id: made[0].id, repeated: false };
    const [first] = await this.side.query("SELECT id FROM outside_calls WHERE name = $1 AND key = $2", [String(payload.name), key]);
    return { id: first.id, repeated: true };
  }

  async waiting(who: Who): Promise<boolean> {
    const [row] = await this.admin.query("SELECT cardinality(pg_blocking_pids($1)) AS n", [this.connections[who].pid]);
    return row.n > 0;
  }

  /** The server process of this request goes away; PostgreSQL notices the lost connection and rolls back. */
  async kill(who: Who): Promise<void> {
    const { runner, pid, gone } = this.connections[who];
    if (!runner.isReleased) await this.admin.query("SELECT pg_terminate_backend($1, 2000)", [pid]);
    // Released before the socket has closed, the dying connection would go back to the pool and to the next request.
    await Promise.race([gone, sleep(2000, undefined, { ref: false })]);
    await runner.release().catch(() => {});
    await this.connect(who);
  }

  async record(request: string, status: number, input: unknown, body: unknown): Promise<void> {
    await this.side.query("INSERT INTO answers (request, status, input, body) VALUES ($1, $2, $3, $4)", [
      request, status, JSON.stringify(input ?? null), JSON.stringify(body ?? null),
    ]).catch((e) => { throw new InputError(`Handler: the answer cannot be stored: ${e.message}`); });
  }

  read(sql: string): Promise<unknown[]> {
    return this.side.query(sql);
  }

  /** After a refused or broken-off order nothing may be left open. */
  async clean(): Promise<void> {
    await this.kill("A");
    await this.kill("B");
  }

  async destroy(): Promise<void> {
    await this.source.destroy().catch(() => {});
    await this.admin.query(`DROP DATABASE IF EXISTS ${this.name} WITH (FORCE)`);
    await this.admin.query(`DROP ROLE IF EXISTS ${this.name}`);
  }
}
