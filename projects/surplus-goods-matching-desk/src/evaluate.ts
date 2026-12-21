import type { Db } from "./sql.ts";
import { approve, getLots, inventory, plan } from "./allocate.ts";
import { openDb, reset } from "./db.ts";
import { applyFilter, parseWithRules, type Filter } from "./search.ts";
import { TODAY } from "./db.ts";

export const REQUESTS: { text: string; want: Filter }[] = [
  { text: "chilled yogurt or milk in New Jersey", want: { category: "dairy", needs_cold: true, region: "NJ" } },
  { text: "salad kits in NYC expiring within 7 days", want: { category: "produce", region: "NYC", expires_within_days: 7 } },
  { text: "canned beans", want: { category: "pantry" } },
  { text: "hand soap from Newark", want: { category: "hygiene", region: "NJ" } },
  { text: "cleaning products", want: { category: "cleaning" } },
];

const same = (a: Filter, b: Filter) => JSON.stringify(Object.entries(a).sort()) === JSON.stringify(Object.entries(b).sort());

function rng(seed: number) {
  let s = seed >>> 0;
  return () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 2 ** 32);
}

/** Approve a random order of proposed and over-sized allocations; the ledger must stay consistent and never break a rule. */
export async function randomRun(db: Db, seed: number, gated = true): Promise<{ ok: boolean; why: string }> {
  await reset(db);
  const rand = rng(seed);
  const lots = await getLots(db);
  for (let i = 0; i < 12; i++) {
    const lot = (await getLots(db))[Math.floor(rand() * lots.length)];
    const p = await plan(db, lot);
    const pool = [...p.lines.map((l) => [l.charity_id, l.units] as const), ["c1", Math.ceil(rand() * 5000)] as const, ["c3", Math.ceil(rand() * 5000)] as const];
    const [charity, units] = pool[Math.floor(rand() * pool.length)];
    if (gated) await approve(db, lot.id, charity, units);
    else await db.query("insert into allocations(lot_id,charity_id,units,pallets,delivery) values ($1,$2,$3,1,'2026-12-22')", [lot.id, charity, units]);
  }
  return audit(db);
}

async function audit(db: Db): Promise<{ ok: boolean; why: string }> {
  const inv = await inventory(db);
  if (inv.units - inv.remaining !== inv.allocated) return { ok: false, why: `units out ${inv.units - inv.remaining} but allocated ${inv.allocated}` };
  const over = await db.query<{ id: string }>("select l.id from lots l where l.units - l.remaining <> (select coalesce(sum(units),0) from allocations a where a.lot_id=l.id)");
  if (over.rows.length) return { ok: false, why: "a lot's remaining does not match its allocations" };
  const cap = await db.query<{ n: string }>("select c.name n from charities c where (select coalesce(sum(pallets),0) from allocations a where a.charity_id=c.id) > c.max_pallets_per_week");
  if (cap.rows.length) return { ok: false, why: `${cap.rows[0].n} is over its weekly capacity` };
  const bad = await db.query<{ n: string }>(
    `select c.name n from allocations a join lots l on l.id=a.lot_id join charities c on c.id=a.charity_id
      where instr(',' || c.categories || ',', ',' || l.category || ',') = 0 or (l.needs_cold and not c.cold_storage) or (l.hazmat and not c.hazmat_ok) or c.tax_exempt_until < a.delivery`,
  );
  return bad.rows.length ? { ok: false, why: `a rule was broken for ${bad.rows[0].n}` } : { ok: true, why: "consistent" };
}

export async function evaluate(runs = 100) {
  const db = await openDb();
  const lots = await getLots(db);
  const search = REQUESTS.map((r) => ({ text: r.text, got: parseWithRules(r.text), want: r.want, ok: same(parseWithRules(r.text), r.want) }));
  const found = search.map((s) => applyFilter(lots, s.got, TODAY).length);
  let good = 0;
  for (let seed = 1; seed <= runs; seed++) if ((await randomRun(db, seed)).ok) good++;
  return { search, found, random: { runs, consistent: good } };
}

if (process.argv[1]?.endsWith("evaluate.ts")) {
  const r = await evaluate();
  for (const s of r.search) console.log(s.ok ? "ok  " : "FAIL", s.text, JSON.stringify(s.got));
  console.log(`random runs consistent: ${r.random.consistent}/${r.random.runs}`);
  process.exit(r.search.every((s) => s.ok) && r.random.consistent === r.random.runs ? 0 : 1);
}
