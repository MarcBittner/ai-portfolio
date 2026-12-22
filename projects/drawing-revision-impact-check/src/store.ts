import type pg from "pg";
import type { Measurement, Part } from "./engineering.js";
import { seedDrawings, seedProduction } from "./seed.js";

export class Store {
  constructor(readonly pool: pg.Pool) {}

  async reset(schema: string) {
    const db = await this.pool.connect();
    try {
      await db.query("BEGIN");
      await db.query("SELECT pg_advisory_xact_lock(1)");
      await db.query(schema);
      const d = seedDrawings();
      await db.query("INSERT INTO drawings VALUES ('A',$1),('B',$2)", [d.A, d.B]);
      const { parts, measurements } = seedProduction();
      await db.query("INSERT INTO parts SELECT * FROM unnest($1::text[], $2::text[])", [parts.map((p) => p.serial), parts.map((p) => p.stage)]);
      await upsert(db, measurements);
      await db.query("COMMIT");
    } catch (err) {
      await db.query("ROLLBACK");
      throw err;
    } finally {
      db.release();
    }
  }

  async drawings(): Promise<{ A: string; B: string }> {
    const { rows } = await this.pool.query<{ rev: string; dxf: string }>("SELECT rev, dxf FROM drawings");
    return Object.fromEntries(rows.map((r) => [r.rev, r.dxf])) as { A: string; B: string };
  }

  async saveRevB(dxf: string) {
    await this.pool.query("UPDATE drawings SET dxf = $1 WHERE rev = 'B'", [dxf]);
  }

  async parts(): Promise<Part[]> {
    return (await this.pool.query<Part>("SELECT serial, stage FROM parts ORDER BY serial")).rows;
  }

  async measurements(): Promise<Measurement[]> {
    return (await this.pool.query<Measurement>('SELECT serial, feature, value_mm AS value FROM measurements ORDER BY serial, feature')).rows;
  }

  /** Re-sending a file changes nothing: one row per serial and feature. */
  async ingest(rows: Measurement[]) {
    return upsert(this.pool, rows);
  }

  async logRun(body: object) {
    await this.pool.query("INSERT INTO runs (body) VALUES ($1)", [JSON.stringify(body)]);
    await this.pool.query("DELETE FROM runs WHERE id <= (SELECT max(id) FROM runs) - 100");
  }

  async runs() {
    return (await this.pool.query("SELECT id, at, body FROM runs ORDER BY id DESC LIMIT 5")).rows;
  }
}

async function upsert(db: pg.Pool | pg.PoolClient, rows: Measurement[]) {
  if (!rows.length) return { inserted: 0, updated: 0 };
  const res = await db.query<{ inserted: boolean }>(
    `INSERT INTO measurements (serial, feature, value_mm)
     SELECT * FROM unnest($1::text[], $2::text[], $3::float8[])
     ON CONFLICT (serial, feature) DO UPDATE SET value_mm = EXCLUDED.value_mm
       WHERE measurements.value_mm IS DISTINCT FROM EXCLUDED.value_mm
     RETURNING (xmax = 0) AS inserted`,
    [rows.map((r) => r.serial), rows.map((r) => r.feature), rows.map((r) => r.value)],
  );
  const inserted = res.rows.filter((r) => r.inserted).length;
  return { inserted, updated: res.rows.length - inserted };
}
