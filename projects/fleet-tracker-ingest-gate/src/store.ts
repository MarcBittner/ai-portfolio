import { readFileSync } from "node:fs";
import pg from "pg";
import type { Message } from "./contract.js";

export type Stored = "stored" | "duplicate" | "late";

export function open(url: string) {
  return new pg.Pool({ connectionString: url, max: 8 });
}

export async function migrate(pool: pg.Pool) {
  await pool.query(readFileSync(new URL("../src/schema.sql", import.meta.url), "utf8"));
}

/**
 * One transaction per event. The primary key makes a resend a no-op, and the guarded upsert
 * keeps an event that arrives late from moving a machine back to where it was.
 */
export async function save(pool: pg.Pool, m: Message, lagMs: number): Promise<Stored> {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    const added = await client.query(
      "INSERT INTO events (event_id, equipment_id, recorded_at, payload, lag_ms) VALUES ($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING",
      [m.event_id, m.equipment_id, m.recorded_at, JSON.stringify(m), lagMs],
    );
    let result: Stored = "duplicate";
    if (added.rowCount) {
      const moved = await client.query(
        `INSERT INTO latest (equipment_id, recorded_at, lat, lon, engine_hours, firmware) VALUES ($1,$2,$3,$4,$5,$6)
         ON CONFLICT (equipment_id) DO UPDATE SET recorded_at = excluded.recorded_at, lat = excluded.lat, lon = excluded.lon,
           engine_hours = excluded.engine_hours, firmware = excluded.firmware
         WHERE latest.recorded_at < excluded.recorded_at`,
        [m.equipment_id, m.recorded_at, m.lat, m.lon, m.engine_hours, m.firmware],
      );
      result = moved.rowCount ? "stored" : "late";
    }
    await client.query("COMMIT");
    return result;
  } catch (error) {
    await client.query("ROLLBACK").catch(() => {});
    throw error;
  } finally {
    client.release();
  }
}
