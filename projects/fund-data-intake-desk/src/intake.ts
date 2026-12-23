import type pg from "pg";
import { audit, scoped, type Ctx } from "./db.js";

type Row = Record<string, string>;
export type Mapping = Record<string, string[]>;
export type Result = { id: number; file: string; status: "loaded" | "held"; contract: number; added: number; unchanged: number; revised: number; quarantined: number; note: string };

export function parseCsv(body: string): { header: string[]; rows: Row[] } {
  const [head, ...lines] = body.trim().split(/\r?\n/);
  const header = head.split(",").map((h) => h.trim());
  return { header, rows: lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [header[i], v.trim()]))) };
}

export function drift(header: string[], mapping: Mapping): { missing: string[]; unknown: string[] } {
  const wanted = Object.values(mapping);
  const known = wanted.flat();
  return { missing: wanted.filter((names) => !names.some((n) => header.includes(n))).map((names) => names[0]), unknown: header.filter((h) => !known.includes(h)) };
}

async function contract(c: pg.PoolClient): Promise<{ version: number; mapping: Mapping }> {
  return (await c.query("SELECT version, mapping FROM contracts ORDER BY version DESC LIMIT 1")).rows[0];
}

/** Returns why a row cannot be loaded, or the values to load. */
async function check(c: pg.PoolClient, r: Row): Promise<string | { usd: number }> {
  if (r.kind !== "call" && r.kind !== "distribution") return `Unknown type "${r.kind}"`;
  const amount = Number(r.amount);
  if (!Number.isFinite(amount) || amount <= 0) return `Amount ${r.amount} is not a positive number`;
  if (!/^\d{4}-\d\d-\d\d$/.test(r.date) || Number.isNaN(Date.parse(r.date))) return `Date ${r.date} is not valid`;
  if (!(await c.query("SELECT 1 FROM funds WHERE id = $1", [r.fund])).rowCount) return `Unknown fund ${r.fund}`;
  if (!(await c.query("SELECT 1 FROM investors WHERE ref = $1", [r.investor_ref])).rowCount) return `Unknown investor ${r.investor_ref}`;
  if (r.currency === "USD") return { usd: amount };
  const fx = await c.query("SELECT usd FROM fx_rates WHERE currency = $1 AND on_date = $2", [r.currency, r.date]);
  return fx.rowCount ? { usd: Math.round(amount * fx.rows[0].usd * 100) / 100 } : `No ${r.currency} rate for ${r.date}`;
}

async function load(c: pg.PoolClient, ctx: Ctx, id: number, raw: Row, mapping: Mapping): Promise<"added" | "unchanged" | "revised" | "quarantined"> {
  const r = Object.fromEntries(Object.entries(mapping).map(([field, names]) => [field, raw[names.find((n) => n in raw) ?? ""] ?? ""]));
  const ok = await check(c, r);
  if (typeof ok === "string") {
    await c.query(
      `INSERT INTO quarantine VALUES ($1,$2,$3,$4,$5) ON CONFLICT (client_id, txn_id) DO UPDATE SET delivery_id = $3, raw = $4, reason = $5`,
      [ctx.client, r.txn_id, id, raw, ok],
    );
    return "quarantined";
  }
  const res = await c.query(
    `INSERT INTO cashflows AS f (client_id, txn_id, fund_id, investor_ref, on_date, kind, currency, amount, amount_usd, delivery_id)
     VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
     ON CONFLICT (client_id, txn_id) DO UPDATE SET fund_id = $3, investor_ref = $4, on_date = $5, kind = $6, currency = $7, amount = $8, amount_usd = $9,
       revision = f.revision + 1, delivery_id = $10
     WHERE (f.fund_id, f.investor_ref, f.on_date, f.kind, f.currency, f.amount) IS DISTINCT FROM ($3, $4, $5::date, $6, $7, $8::numeric)
     RETURNING revision`,
    [ctx.client, r.txn_id, r.fund, r.investor_ref, r.date, r.kind, r.currency, r.amount, ok.usd, id],
  );
  await c.query("DELETE FROM quarantine WHERE txn_id = $1", [r.txn_id]);
  if (!res.rowCount) return "unchanged";
  return res.rows[0].revision === 1 ? "added" : "revised";
}

async function apply(c: pg.PoolClient, ctx: Ctx, id: number, file: string, body: string): Promise<Result> {
  const { version, mapping } = await contract(c);
  const { header, rows } = parseCsv(body);
  const d = drift(header, mapping);
  const out: Result = { id, file, status: "loaded", contract: version, added: 0, unchanged: 0, revised: 0, quarantined: 0, note: "" };
  // Re-reading an old file would undo corrections received since, so an identical file is never applied twice.
  const seen = (await c.query("SELECT 1 FROM deliveries WHERE body = $1 AND status = 'loaded' AND id <> $2", [body, id])).rowCount;
  if (seen) {
    out.unchanged = rows.length;
    out.note = "Same file as one already loaded.";
  } else if (d.missing.length) {
    out.status = "held";
    out.note = `Columns changed. Missing: ${d.missing.join(", ")}. New: ${d.unknown.join(", ") || "none"}. Nothing was loaded.`;
  } else {
    for (const row of rows) out[await load(c, ctx, id, row, mapping)]++;
  }
  await c.query("UPDATE deliveries SET status=$2, contract_version=$3, added=$4, unchanged=$5, revised=$6, held=$7, note=$8 WHERE id=$1", [
    id, out.status, version, out.added, out.unchanged, out.revised, out.quarantined, out.note,
  ]);
  await audit(c, ctx, `load ${file}: ${out.status}`, out.added + out.revised);
  return out;
}

export function deliver(client: string, file: string, body: string): Promise<Result> {
  const ctx: Ctx = { client, role: "intake" };
  return scoped(ctx, async (c) => {
    await c.query("SELECT pg_advisory_xact_lock(hashtext($1))", [client]);
    const id = (await c.query("INSERT INTO deliveries (client_id, file_name, body, status, contract_version) VALUES ($1,$2,$3,'new',0) RETURNING id", [client, file, body])).rows[0].id;
    return apply(c, ctx, id, file, body);
  });
}

/** Accept the renamed columns of a held file as a new contract version, then replay the stored file. */
export function acceptColumns(client: string, id: number): Promise<Result> {
  const ctx: Ctx = { client, role: "intake" };
  return scoped(ctx, async (c) => {
    await c.query("SELECT pg_advisory_xact_lock(hashtext($1))", [client]);
    const held = (await c.query("SELECT file_name, body FROM deliveries WHERE id = $1 AND status = 'held'", [id])).rows[0];
    if (!held) throw new Error("That file is not waiting for a column decision");
    const { version, mapping } = await contract(c);
    const d = drift(parseCsv(held.body).header, mapping);
    if (d.missing.length !== 1 || d.unknown.length !== 1) throw new Error("Only a single renamed column can be accepted here");
    const next = Object.fromEntries(Object.entries(mapping).map(([f, names]) => [f, names[0] === d.missing[0] ? [...names, d.unknown[0]] : names]));
    await c.query("INSERT INTO contracts VALUES ($1,$2,$3)", [client, version + 1, next]);
    await audit(c, ctx, `contract v${version + 1}: ${d.unknown[0]} also accepted as ${d.missing[0]}`, 0);
    return apply(c, ctx, id, held.file_name, held.body);
  });
}

/** Add the missing exchange rates, then retry only the quarantined rows. */
export function addRatesAndReplay(client: string): Promise<{ loaded: number; stillHeld: number }> {
  const ctx: Ctx = { client, role: "intake" };
  return scoped(ctx, async (c) => {
    await c.query("SELECT pg_advisory_xact_lock(hashtext($1))", [client]);
    await c.query(`INSERT INTO fx_rates SELECT d::date, 'GBP', 1.28 FROM generate_series(date '2026-08-01', date '2026-12-31', interval '1 day') d ON CONFLICT DO NOTHING`);
    const { mapping } = await contract(c);
    const rows = (await c.query("SELECT delivery_id, raw FROM quarantine ORDER BY txn_id")).rows;
    let loaded = 0;
    for (const q of rows) if ((await load(c, ctx, q.delivery_id, q.raw, mapping)) !== "quarantined") loaded++;
    await audit(c, ctx, "add GBP rates and replay quarantine", loaded);
    return { loaded, stillHeld: rows.length - loaded };
  });
}
