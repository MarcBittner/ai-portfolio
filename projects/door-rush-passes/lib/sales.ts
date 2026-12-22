import { randomUUID } from "node:crypto";
import { db } from "./db";
import { signPass } from "./pass";

export type Mode = "safe" | "naive";
export type Sale =
  | { status: "sold" | "repeat"; passId: string; token: string }
  | { status: "sold_out" };

const CARD_MS = 15;
const chargeCard = () => new Promise((r) => setTimeout(r, CARD_MS));

export async function openNight(night: string, capacity: number) {
  const { pool } = await db();
  await pool.query("DELETE FROM night WHERE created < now() - interval '1 hour'");
  await pool.query("INSERT INTO night (id, capacity) VALUES ($1, $2) ON CONFLICT DO NOTHING", [night, capacity]);
}

async function mint(night: string, guest: string) {
  const { keys } = await db();
  const id = randomUUID().slice(0, 8);
  return { id, token: await signPass({ id, night, guest, kind: "Skip the line" }, keys.privateKey) };
}

// Claim the idempotency key and one unit of capacity in a single transaction, then charge.
async function buySafe(night: string, key: string, guest: string): Promise<Sale> {
  const { pool } = await db();
  const pass = await mint(night, guest);
  const c = await pool.connect();
  try {
    await c.query("BEGIN");
    const claim = await c.query(
      "INSERT INTO purchase (night, key, pass_id) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING RETURNING key",
      [night, key, pass.id],
    );
    if (!claim.rowCount) {
      const { rows } = await c.query(
        "SELECT p.id, p.token FROM purchase u JOIN pass p ON p.id = u.pass_id WHERE u.night = $1 AND u.key = $2",
        [night, key],
      );
      await c.query("COMMIT");
      return { status: "repeat", passId: rows[0].id, token: rows[0].token };
    }
    const seat = await c.query("UPDATE night SET sold = sold + 1 WHERE id = $1 AND sold < capacity", [night]);
    if (!seat.rowCount) {
      await c.query("ROLLBACK");
      return { status: "sold_out" };
    }
    await c.query("INSERT INTO pass (id, night, guest, token) VALUES ($1, $2, $3, $4)", [pass.id, night, guest, pass.token]);
    await c.query("COMMIT");
  } catch (e) {
    await c.query("ROLLBACK");
    throw e;
  } finally {
    c.release();
  }
  await chargeCard();
  return { status: "sold", passId: pass.id, token: pass.token };
}

// The shortcut, kept on purpose for comparison: check, charge, then write, with no retry key.
async function buyNaive(night: string, guest: string): Promise<Sale> {
  const { pool } = await db();
  const { rows } = await pool.query("SELECT sold < capacity AS open FROM night WHERE id = $1", [night]);
  if (!rows[0]?.open) return { status: "sold_out" };
  await chargeCard();
  const pass = await mint(night, guest);
  await pool.query("INSERT INTO pass (id, night, guest, token) VALUES ($1, $2, $3, $4)", [pass.id, night, guest, pass.token]);
  await pool.query("UPDATE night SET sold = sold + 1 WHERE id = $1", [night]);
  return { status: "sold", passId: pass.id, token: pass.token };
}

export function buy(night: string, key: string, guest: string, mode: Mode = "safe") {
  return mode === "safe" ? buySafe(night, key, guest) : buyNaive(night, guest);
}

export type Rush = {
  mode: Mode; capacity: number; buyers: number; requests: number; passes: number;
  oversold: number; chargedTwice: number; repeats: number; soldOut: number; p50: number; p95: number;
};

export async function rush(mode: Mode, buyers = 400, capacity = 120): Promise<Rush> {
  const { pool } = await db();
  const night = `rush-${randomUUID()}`;
  await openNight(night, capacity);
  const started = performance.now();
  const times: number[] = [];
  const calls: Promise<Sale>[] = [];
  for (let i = 0; i < buyers; i++) {
    // Every fourth phone gets no reply in time and sends the same purchase again.
    for (let n = 0; n < (i % 4 === 0 ? 2 : 1); n++) {
      calls.push(
        buy(night, `buyer-${i}`, `Guest ${i + 1}`, mode).then((sale) => {
          times.push(performance.now() - started);
          return sale;
        }),
      );
    }
  }
  const sales = await Promise.all(calls);
  const { rows } = await pool.query(
    "SELECT count(*)::int AS passes, (count(*) - count(DISTINCT guest))::int AS twice FROM pass WHERE night = $1",
    [night],
  );
  await pool.query("DELETE FROM night WHERE id = $1", [night]);
  times.sort((a, b) => a - b);
  const pct = (p: number) => Math.round(times[Math.floor((times.length - 1) * p)]);
  return {
    mode, capacity, buyers, requests: calls.length,
    passes: rows[0].passes,
    oversold: Math.max(0, rows[0].passes - capacity),
    chargedTwice: rows[0].twice,
    repeats: sales.filter((s) => s.status === "repeat").length,
    soldOut: sales.filter((s) => s.status === "sold_out").length,
    p50: pct(0.5),
    p95: pct(0.95),
  };
}
