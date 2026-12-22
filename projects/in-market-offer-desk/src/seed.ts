import type pg from "pg";
import { fraction } from "./domain.js";
import { CHANNELS } from "./types.js";

const PRODUCTS: [string, string, number][] = [
  ["Washed linen sheet set", "Bedding", 189],
  ["Percale duvet cover", "Bedding", 129],
  ["Down alternative pillow pair", "Bedding", 72],
  ["Waffle bath towel set", "Bath", 68],
  ["Ribbed bath mat", "Bath", 34],
  ["Waffle robe", "Bath", 88],
  ["Organic cotton pajama set", "Sleepwear", 98],
  ["Gauze sleep shirt", "Sleepwear", 64],
  ["Merino sleep socks", "Sleepwear", 22],
];
const FIRST = ["Ana", "Ben", "Chloe", "Dev", "Elena", "Finn", "Grace", "Hugo", "Iris", "Jonah", "Kira", "Luis", "Maya", "Noor", "Omar", "Priya", "Quinn", "Rosa", "Sam", "Tess"];
const LAST = "ABCDEFGHJKLMNPRSTVW";
export const SHOPPERS = 600;
const DAY = 86_400_000;

export async function seed(db: pg.ClientBase, now = Date.now()) {
  const ago = (days: number) => new Date(now - days * DAY).toISOString();
  for (const [i, [name, category, price]] of PRODUCTS.entries()) {
    await db.query("INSERT INTO products VALUES ($1,$2,$3,$4)", [i + 1, name, category, price]);
  }
  const shoppers: unknown[] = [];
  const events: unknown[] = [];
  const orders: unknown[] = [];
  for (let id = 1; id <= SHOPPERS; id++) {
    const r = (k: string) => fraction(`${k}:${id}`);
    const optedIn = CHANNELS.filter((c) => r(`opt-${c}`) < { email: 0.7, app: 0.45, assistant: 0.3, publisher: 0.25 }[c]);
    shoppers.push({ id, name: `${FIRST[id % FIRST.length]} ${LAST[Math.floor(r("last") * LAST.length)]}.`, opted_in: optedIn });
    const main = 1 + Math.floor(r("product") * PRODUCTS.length);
    const heat = r("heat") ** 1.6;
    const n = 1 + Math.floor(heat * 9);
    for (let e = 0; e < n; e++) {
      const k = r(`kind${e}`) * (0.4 + heat);
      events.push({
        shopper_id: id,
        product_id: r(`other${e}`) < 0.8 ? main : 1 + Math.floor(r(`alt${e}`) * PRODUCTS.length),
        kind: k > 1.0 ? "checkout" : k > 0.75 ? "cart" : k > 0.5 ? "compare" : "view",
        at: ago(r(`age${e}`) * (heat > 0.5 ? 5 : 20)),
      });
    }
    if (r("bought") < 0.12) {
      orders.push({ shopify_id: 1000 + id, shopper_id: id, total: PRODUCTS[main - 1]![2], at: ago(2 + r("when") * 60) });
    }
  }
  await db.query("INSERT INTO shoppers SELECT * FROM jsonb_to_recordset($1) AS t(id int, name text, opted_in text[])", [JSON.stringify(shoppers)]);
  await db.query(
    "INSERT INTO events (shopper_id, product_id, kind, at) SELECT * FROM jsonb_to_recordset($1) AS t(shopper_id int, product_id int, kind text, at timestamptz)",
    [JSON.stringify(events)],
  );
  await db.query(
    `INSERT INTO orders (shopify_id, shopper_id, total_usd, discount_usd, at)
     SELECT shopify_id, shopper_id, total, 0, at FROM jsonb_to_recordset($1) AS t(shopify_id bigint, shopper_id int, total numeric, at timestamptz)`,
    [JSON.stringify(orders)],
  );
}
