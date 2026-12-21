import pg from "pg";
import { readFileSync } from "node:fs";
import { parseFeed } from "./feeds.js";
import { reviewDocs, type Review } from "./fraud.js";
import { FeedError } from "./types.js";

export type Outcome = "accepted" | "duplicate" | "dead_letter";
export type Result = { outcome: Outcome; source: string; externalId: string; reason?: string; review?: Review };

const URL = () => process.env.DATABASE_URL ?? "postgres://postgres@127.0.0.1:5432/postgres";

export class Db {
  constructor(private pool: pg.Pool, private schema: string) {}
  query<T extends pg.QueryResultRow = any>(sql: string, params?: unknown[]) {
    return this.pool.query<T>(sql, params as any[]);
  }
  async transaction<T>(fn: (tx: Db) => Promise<T>): Promise<T> {
    const c = await this.pool.connect();
    try {
      await c.query("BEGIN");
      const r = await fn(new Db({ query: (s: string, p: any[]) => c.query(s, p) } as unknown as pg.Pool, this.schema));
      await c.query("COMMIT");
      return r;
    } catch (e) {
      await c.query("ROLLBACK");
      throw e;
    } finally {
      c.release();
    }
  }
  async close() {
    await this.pool.query(`DROP SCHEMA IF EXISTS ${this.schema} CASCADE`);
    await this.pool.end();
  }
}

let n = 0;
export async function openDb(): Promise<Db> {
  const schema = `desk_${process.pid}_${Date.now()}_${n++}`;
  const admin = new pg.Pool({ connectionString: URL(), max: 1 });
  await admin.query(`CREATE SCHEMA ${schema}`);
  await admin.end();
  const pool = new pg.Pool({ connectionString: URL(), max: 4, options: `-c search_path=${schema}` });
  await pool.query(readFileSync("sql/schema.sql", "utf8"));
  return new Db(pool, schema);
}

export async function ingest(db: Db, source: string, raw: string, idemKey?: string): Promise<Result> {
  let app;
  try {
    app = parseFeed(source, raw);
  } catch (e) {
    if (!(e instanceof FeedError)) throw e;
    await db.query("INSERT INTO dead_letters(source, reason, raw) VALUES ($1,$2,$3)", [source, e.message, raw.replaceAll("\0", "").slice(0, 4000)]);
    await db.query("INSERT INTO deliveries(source, external_id, outcome) VALUES ($1,'?','dead_letter')", [source]);
    return { outcome: "dead_letter", source, externalId: "?", reason: e.message };
  }
  const reused = new Map<string, string>();
  const seen = await db.query<{ hash: string; applicant: string }>(
    `SELECT d.hash, a.applicant FROM documents d JOIN applications a ON a.id = d.application_id
     WHERE d.hash = ANY($1) AND NOT (a.source = $2 AND a.external_id = $3) AND lower(a.email) <> $4`,
    [app.docs.map((d) => d.hash), app.source, app.externalId, app.email],
  );
  for (const r of seen.rows) reused.set(r.hash, r.applicant);
  const review = reviewDocs(app, reused);
  return db.transaction(async (tx) => {
    const ins = await tx.query<{ id: number }>(
      `INSERT INTO applications(source, external_id, property, unit, applicant, email, monthly_income, score, verdict, flags)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) ON CONFLICT (source, external_id) DO NOTHING RETURNING id`,
      [app.source, app.externalId, app.property, app.unit, app.applicant, app.email, app.monthlyIncome, review.score, review.verdict, JSON.stringify(review.flags)],
    );
    if (!ins.rows.length) {
      await tx.query("INSERT INTO deliveries(source, external_id, outcome) VALUES ($1,$2,'duplicate')", [app.source, app.externalId]);
      return { outcome: "duplicate" as const, source, externalId: app.externalId };
    }
    for (const d of app.docs)
      await tx.query(
        "INSERT INTO documents(application_id, kind, hash, tool, created, modified) VALUES ($1,$2,$3,$4,$5,$6)",
        [ins.rows[0].id, d.kind, d.hash, d.tool, d.created, d.modified],
      );
    await tx.query("INSERT INTO deliveries(source, external_id, outcome) VALUES ($1,$2,'accepted')", [app.source, app.externalId]);
    return { outcome: "accepted" as const, source, externalId: app.externalId, review };
  });
}

export async function queue(db: Db) {
  const r = await db.query(
    `SELECT id, source, external_id AS "externalId", property, unit, applicant, score, verdict, flags
     FROM applications ORDER BY score DESC, id`,
  );
  return r.rows;
}

export async function deadLetters(db: Db) {
  return (await db.query(`SELECT id, source, reason, raw FROM dead_letters ORDER BY id`)).rows;
}

export async function feedHealth(db: Db) {
  const r = await db.query<{ source: string; delivered: number; accepted: number; duplicate: number; dead: number; review: number; hold: number }>(
    `SELECT s.source,
       count(d.*)::int AS delivered,
       count(*) FILTER (WHERE d.outcome='accepted')::int AS accepted,
       count(*) FILTER (WHERE d.outcome='duplicate')::int AS duplicate,
       count(*) FILTER (WHERE d.outcome='dead_letter')::int AS dead,
       (SELECT count(*) FROM applications a WHERE a.source=s.source AND a.verdict='review')::int AS review,
       (SELECT count(*) FROM applications a WHERE a.source=s.source AND a.verdict='hold')::int AS hold
     FROM (VALUES ('feed-a'),('feed-b'),('feed-c')) s(source)
     LEFT JOIN deliveries d ON d.source = s.source GROUP BY s.source ORDER BY s.source`,
  );
  return r.rows;
}
