import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { join } from "node:path";
import { catalog, editBrandStores, syncCatalog } from "./catalog";
import { CartLine, checkout, reconcile, Refused, refund } from "./checkout";
import { pool } from "./db";
import { photo } from "./photos";
import { seed, SHOPPER } from "./seed";

export async function state() {
  const q = async (sql: string) => (await pool.query(sql)).rows;
  const [variants, orders, lines, accounts, ledger, updates, check] = await Promise.all([
    catalog(),
    q("SELECT id, status, total_cents, credit_cents, card_cents FROM orders ORDER BY id DESC LIMIT 8"),
    q("SELECT l.*, v.product, v.option_label FROM order_lines l JOIN variants v USING (sku) ORDER BY l.id"),
    q("SELECT id, label, balance_cents FROM accounts ORDER BY id"),
    q("SELECT p.id, t.order_id, t.kind, a.label, p.amount_cents FROM ledger_postings p JOIN ledger_txns t ON t.id = p.txn_id JOIN accounts a ON a.id = p.account_id ORDER BY p.id DESC LIMIT 40"),
    q("SELECT id, sku, product, option_label, status, note FROM brand_updates ORDER BY id DESC LIMIT 6"),
    q(`SELECT
         (SELECT coalesce(sum(amount_cents),0) FROM processor_charges) - (SELECT coalesce(sum(amount_cents),0) FROM processor_refunds) AS provider_cents,
         -(SELECT balance_cents FROM accounts WHERE id = 'card') AS ledger_cents,
         (SELECT sum(balance_cents) FROM accounts) AS all_accounts_cents,
         (SELECT count(*) FROM orders WHERE status IN ('pending','unknown')) AS unfinished`),
  ]);
  const num = Object.fromEntries(Object.entries(check[0]).map(([k, v]) => [k, Number(v)]));
  return {
    variants,
    credit_cents: accounts.find((a) => a.id === `credit:${SHOPPER}`)?.balance_cents ?? 0,
    orders: orders.map((o) => ({ ...o, lines: lines.filter((l) => l.order_id === o.id) })),
    accounts,
    ledger,
    updates: updates.reverse(),
    check: num as { provider_cents: number; ledger_cents: number; all_accounts_cents: number; unfinished: number },
  };
}

/** Two checkouts for the same last units at the same moment. */
async function race(): Promise<string> {
  const v = (await pool.query("SELECT sku, product, option_label, price_cents, stock FROM variants WHERE stock > 0 ORDER BY stock, sku LIMIT 1")).rows[0];
  if (!v) return "Everything is sold out. Press Reset.";
  const line: CartLine = { sku: v.sku, qty: v.stock, unit_cents: v.price_cents };
  const buy = () => checkout({ key: randomUUID(), lines: [line], useCredit: false, network: "ok" });
  const results = await Promise.allSettled([buy(), buy()]);
  const said = results.map((r, i) => `Shopper ${i + 1}: ${r.status === "fulfilled" ? r.value.message : (r.reason as Error).message}`);
  return `Both asked for the last ${v.stock} of ${v.product} (${v.option_label}). ${said.join(" ")}`;
}

async function body(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 10_000) throw new Refused("Request too large.", 413);
  }
  try {
    const value = text ? JSON.parse(text) : {};
    if (value && typeof value === "object") return value;
  } catch {
    /* falls through */
  }
  throw new Refused("Send a JSON object.", 400);
}

const KEY = /^[\w-]{8,64}$/;

function cart(b: Record<string, unknown>): CartLine[] {
  const lines = b.lines as CartLine[];
  const ok =
    Array.isArray(lines) && lines.length > 0 && lines.length <= 20 &&
    new Set(lines.map((l) => l?.sku)).size === lines.length &&
    lines.every((l) => l && typeof l.sku === "string" && Number.isInteger(l.qty) && l.qty > 0 && l.qty <= 20 && Number.isInteger(l.unit_cents));
  if (!ok) throw new Refused("The cart is empty or not valid.", 400);
  return lines;
}

async function api(path: string, req: IncomingMessage): Promise<object> {
  if (req.method === "GET" && path === "/api/state") return state();
  if (req.method !== "POST") throw new Refused("Not found.", 404);
  const b = await body(req);
  if (path === "/api/reset") {
    await seed();
    return { message: "Sample data reset." };
  }
  // Visitors share one database, so it starts over before it grows without limit.
  if ((await pool.query("SELECT count(*)::int AS n FROM ledger_postings")).rows[0].n > 2000) await seed();
  if (path === "/api/checkout") {
    if (typeof b.key !== "string" || !KEY.test(b.key)) throw new Refused("A payment key is required.", 400);
    const network = b.network === "lost_reply" || b.network === "declined" ? b.network : "ok";
    return checkout({ key: b.key, lines: cart(b), useCredit: b.useCredit === true, network });
  }
  if (path === "/api/refund") {
    if (typeof b.key !== "string" || !KEY.test(b.key) || !Number.isInteger(b.orderId) || !Number.isInteger(b.lineId)) {
      throw new Refused("An order, a line and a refund key are required.", 400);
    }
    return { message: await refund(b.orderId as number, b.lineId as number, b.key) };
  }
  if (path === "/api/reconcile") return { message: await reconcile() };
  if (path === "/api/brands/edit") return { message: await editBrandStores() };
  if (path === "/api/sync") return { message: await syncCatalog() };
  if (path === "/api/race") return { message: await race() };
  throw new Refused("Not found.", 404);
}

function send(res: ServerResponse, status: number, type: string, data: string | Buffer): void {
  res.writeHead(status, { "content-type": type, "cache-control": "no-store", "x-content-type-options": "nosniff" });
  res.end(data);
}

export function app(publicDir = join(process.cwd(), "dist", "public")) {
  const files: Record<string, [string, string]> = {
    "/": ["index.html", "text/html; charset=utf-8"],
    "/app.js": ["app.js", "text/javascript"],
  };
  return createServer(async (req, res) => {
    const path = (req.url ?? "/").split("?")[0];
    const json = (status: number, value: object) => send(res, status, "application/json", JSON.stringify(value));
    try {
      if (path === "/health") {
        await pool.query("SELECT 1");
        return json(200, { ok: true });
      }
      if (path.startsWith("/api/")) return json(200, await api(path, req));
      const svg = path.startsWith("/photos/") ? photo(path.slice(8, -4)) : undefined;
      if (svg) return send(res, 200, "image/svg+xml", svg);
      const file = files[path];
      if (!file) return json(404, { error: "Not found." });
      send(res, 200, file[1], await readFile(join(publicDir, file[0])));
    } catch (e) {
      if (e instanceof Refused) return json(e.status, { error: e.message });
      console.error(e);
      json(500, { error: "Something went wrong." });
    }
  });
}
