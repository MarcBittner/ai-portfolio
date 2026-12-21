import type { Db } from "./db.ts";
import type { Chat } from "./llm.ts";
import { CATEGORIES } from "./types.ts";

export type Filter = { category?: string; state?: string; coldStorage?: boolean; minCapacity?: number };

const STATES = new Set(["NY", "NJ", "PA", "MA", "MD", "OH", "IL", "GA", "FL", "TX", "CO", "AZ", "CA", "WA", "MI"]);

export function validate(raw: unknown): Filter {
  const o = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const f: Filter = {};
  if (typeof o.category === "string" && (CATEGORIES as readonly string[]).includes(o.category)) f.category = o.category;
  if (typeof o.state === "string" && STATES.has(o.state.toUpperCase())) f.state = o.state.toUpperCase();
  if (typeof o.coldStorage === "boolean") f.coldStorage = o.coldStorage;
  if (typeof o.minCapacity === "number" && Number.isFinite(o.minCapacity)) f.minCapacity = Math.min(Math.max(Math.round(o.minCapacity), 0), 20000);
  return f;
}

const WORDS: [RegExp, Category][] = [
  [/produce|fresh|salad|dairy|yogurt|vegetable/, "fresh produce"],
  [/food|pantry|canned|pasta|meal/, "packaged food"],
  [/cloth|apparel|coat|jacket/, "apparel"],
  [/hygiene|soap|toothpaste|shampoo/, "hygiene"],
  [/towel|bedding|household|blanket/, "household"],
  [/school|backpack|notebook|pencil/, "school supplies"],
];
type Category = (typeof CATEGORIES)[number];

const STATE_NAMES: Record<string, string> = {
  "new york": "NY", "new jersey": "NJ", pennsylvania: "PA", massachusetts: "MA", maryland: "MD", ohio: "OH", illinois: "IL",
  georgia: "GA", florida: "FL", texas: "TX", colorado: "CO", arizona: "AZ", california: "CA", washington: "WA", michigan: "MI",
};

export function ruleParse(q: string): Filter {
  const s = q.toLowerCase();
  const f: Filter = {};
  const hit = WORDS.find(([re]) => re.test(s));
  if (hit) f.category = hit[1];
  for (const [name, code] of Object.entries(STATE_NAMES)) if (s.includes(name)) f.state = code;
  const code = q.match(/\b([A-Z]{2})\b/);
  if (!f.state && code && STATES.has(code[1])) f.state = code[1];
  if (/cold|refrigerat|freezer|chilled/.test(s)) f.coldStorage = true;
  const cap = s.replace(/,/g, "").match(/(\d{3,5})\s*(?:lbs|pounds|lb)/);
  if (cap) f.minCapacity = Number(cap[1]);
  return f;
}

const SYSTEM = `Turn the user's question into JSON with optional keys: category (one of ${CATEGORIES.join(", ")}), state (two-letter US code), coldStorage (true/false), minCapacity (pounds per week, number). Reply with the JSON only.`;

export async function ask(db: Db, chat: Chat, q: string, visitor: string) {
  const reply = await chat(SYSTEM, q.slice(0, 300), visitor, 80);
  let filter: Filter | undefined;
  let by = "built-in rules";
  if (reply.text) {
    const m = reply.text.match(/\{[\s\S]*\}/);
    try {
      const f = validate(m ? JSON.parse(m[0]) : null);
      if (Object.keys(f).length) { filter = f; by = "model"; }
    } catch { /* fall through to rules */ }
  }
  if (!filter) filter = ruleParse(q);
  const params: unknown[] = [];
  const where = ["c.tax_status = 'active'"];
  if (filter.category) { params.push(filter.category); where.push(`EXISTS (SELECT 1 FROM charity_categories k WHERE k.charity_id = c.id AND k.category = $${params.length})`); }
  if (filter.state) { params.push(filter.state); where.push(`c.state = $${params.length}`); }
  if (filter.coldStorage) where.push("c.cold_storage = 1");
  if (filter.minCapacity) { params.push(filter.minCapacity); where.push(`l.free_lbs >= $${params.length}`); }
  const { rows } = await db.query(
    `SELECT c.id, c.name, c.city, c.state, c.cold_storage, l.free_lbs
       FROM charities c JOIN charity_load l ON l.charity_id = c.id
      WHERE ${where.join(" AND ")} ORDER BY l.free_lbs DESC, c.id LIMIT 12`,
    params,
  );
  return { filter, interpretedBy: by, tier: reply.tier, label: reply.label, rows };
}
