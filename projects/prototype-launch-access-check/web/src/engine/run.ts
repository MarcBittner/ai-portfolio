import { PGlite, type Extensions } from "@electric-sql/pglite";
import { pgcrypto } from "@electric-sql/pglite/contrib/pgcrypto";
import { uuid_ossp } from "@electric-sql/pglite/contrib/uuid_ossp";
import { Checker } from "./check";
import { fitAgreement, inspect } from "./inspect";
import { setScene } from "./people";
import { AUTO_GRANT, PLATFORM } from "./platform";
import { splitSql } from "./split";
import type { Agreement, Report, Schema } from "./types";

export interface RunInput { sql: string; agreement: Agreement | null; autoGrant: boolean; repair?: string }
export interface RunResult { schema: Schema; agreement: Agreement; guessed: string[]; report: Report }

export class SqlError extends Error {
  constructor(public where: "prototype" | "repair", public line: number, message: string, public statement: string) { super(message); }
}

export const LIMITS = { characters: 400_000, tables: 60 };

/** Statements that set up parts of the platform this check does not have and access does not depend on. */
const SKIP = /^(create\s+extension|comment\s+on\s+extension|alter\s+extension|(create|alter)\s+publication|(create|alter)\s+event\s+trigger|select\s+cron\.)/i;

async function load(db: PGlite, sql: string, where: "prototype" | "repair"): Promise<string[]> {
  const skipped: string[] = [];
  const statements = splitSql(sql);
  if (where === "prototype" && !statements.length) throw new SqlError(where, 0, "There is no SQL here to check.", "");
  for (const s of statements) {
    if (SKIP.test(s.text)) { skipped.push(s.text.split("\n")[0].slice(0, 90)); continue; }
    if (/^copy\s[\s\S]*from\s+stdin/i.test(s.text)) throw new SqlError(where, s.line, "COPY blocks cannot be read here. Export the rows as INSERT statements, or leave them out.", s.text.slice(0, 120));
    try {
      await db.query(s.text);
    } catch (e) {
      throw new SqlError(where, s.line, (e as Error).message, s.text.slice(0, 300));
    }
  }
  // A pasted script may leave a transaction, a role or a search path behind.
  await db.exec("rollback; reset session authorization; reset role; reset all; set search_path = public, extensions; set check_function_bodies = on;");
  return skipped;
}

const prepared = new Map<boolean, Promise<File | Blob>>();

/** A new database each time. The empty platform is built once and copied, which is about seven times faster than starting over. */
async function freshDatabase(sql: string): Promise<PGlite> {
  const crypto = /\b(crypt|gen_salt|digest|hmac|gen_random_bytes|pgp_\w+|encrypt|decrypt)\s*\(|pgcrypto/i.test(sql);
  const extensions: Extensions = crypto ? { uuid_ossp, pgcrypto } : { uuid_ossp };
  if (!prepared.has(crypto)) {
    const build = (async () => {
      const db = await PGlite.create({ extensions });
      await db.exec(PLATFORM);
      await db.exec(`create extension "uuid-ossp" schema extensions; ${crypto ? "create extension pgcrypto schema extensions;" : ""}`);
      const dir = await db.dumpDataDir("none");
      await db.close();
      return dir;
    })();
    build.catch(() => prepared.delete(crypto));
    prepared.set(crypto, build);
  }
  return PGlite.create({ extensions, loadDataDir: await prepared.get(crypto)! });
}

/** Builds the prototype's database, applies a repair if there is one, and tries every promise against it. */
export async function runCheck(input: RunInput): Promise<RunResult> {
  if (input.sql.length > LIMITS.characters) throw new SqlError("prototype", 0, `This is ${input.sql.length.toLocaleString("en-US")} characters of SQL. The limit is ${LIMITS.characters.toLocaleString("en-US")}: leave out the data.`, "");
  const db = await freshDatabase(`${input.sql}\n${input.repair ?? ""}`);
  try {
    if (input.autoGrant) await db.exec(AUTO_GRANT);
    await db.exec("set search_path = public, extensions");
    const skipped = await load(db, input.sql, "prototype");
    if (input.repair?.trim()) skipped.push(...(await load(db, input.repair, "repair")));
    const schema = await inspect(db);
    if (!schema.relations.length) throw new SqlError("prototype", 0, "This SQL makes no table or view in the schema \"public\", so there is nothing to try.", "");
    if (schema.relations.length > LIMITS.tables) throw new SqlError("prototype", 0, `This SQL makes ${schema.relations.length} tables and views. The limit is ${LIMITS.tables}.`, "");
    const { agreement, guessed } = fitAgreement(schema, input.agreement);
    const { people, notes } = await setScene(db, schema, agreement);
    const checker = new Checker(db, schema, agreement, people, notes);
    const result = await checker.run();
    const questions = notes[""] ? [{ id: "staff", title: "Say how staff are marked", why: notes[""] }, ...schema.questions] : schema.questions;
    return { schema, agreement, guessed, report: { ...result, questions, people: people.map((p) => p.label), skipped, requests: checker.requests } };
  } finally {
    await db.close();
  }
}
