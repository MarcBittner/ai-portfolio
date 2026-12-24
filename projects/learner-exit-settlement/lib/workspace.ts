import { randomUUID } from "node:crypto";
import { tx, type Client } from "./db";
import { load, move, Refusal, say, settleWithinLimit, type CaseRow } from "./engine";
import { daysBetween, usd, whyPerson, type Item, type Kind, type Plan, type Rule, type State } from "./plan";

export interface NewItem { kind: Kind; what: string; amount: number; bought_on: string; state: State; vendor?: "packing" | "shipped" }
export interface NewCase {
  id: string; program: string; rule: Rule; term_start: string; term_end: string; count_day: string | null; released: number;
  left_on: string; notice_on: string; items: NewItem[];
}
const TERM = { term_start: "2026-09-01", term_end: "2027-01-15", released: 90_000 };
const DAY = { ...TERM, program: "Northfield, by day", rule: "by_day" as const, count_day: null };
const COUNT = { ...TERM, program: "Southgate, count day", rule: "count_day" as const, count_day: "2026-10-01" };
const MONTH = { ...TERM, program: "Riverbend, by month", rule: "by_month" as const, count_day: null };
const i = (bought_on: string, kind: Kind, what: string, amount: number, state: State, vendor?: NewItem["vendor"]): NewItem => ({ bought_on, kind, what, amount, state, vendor });

const SAMPLE: NewCase[] = [
  { ...DAY, id: "L-2041", left_on: "2026-10-19", notice_on: "2026-11-09", items: [
    i("2026-09-08", "order", "Reading curriculum", 21_000, "paid"), i("2026-09-10", "renewal", "Math app, monthly", 1_500, "active"),
    i("2026-09-22", "claim", "Microscope", 14_550, "paid"), i("2026-10-12", "claim", "Piano lessons", 12_000, "approved"),
    i("2026-10-28", "order", "Art kit", 6_400, "ordered", "shipped"), i("2026-10-30", "order", "Robotics kit", 18_900, "shipped"),
    i("2026-11-02", "claim", "Museum pass", 4_800, "sent")] },
  { ...DAY, id: "L-2052", left_on: "2026-11-02", notice_on: "2026-11-04", items: [
    i("2026-09-04", "order", "Science lab box", 24_000, "paid"), i("2026-10-05", "claim", "Swim class", 16_000, "paid"),
    i("2026-11-06", "claim", "Tablet", 21_900, "paid"), i("2026-11-07", "claim", "Tablet case", 2_900, "review")] },
  { ...COUNT, id: "L-2017", left_on: "2026-10-05", notice_on: "2026-10-08", items: [
    i("2026-09-03", "order", "History course", 38_000, "paid"), i("2026-09-20", "claim", "Art supplies", 26_000, "paid"),
    i("2026-10-06", "order", "Globe", 5_200, "ordered", "packing")] },
  { ...MONTH, id: "L-2023", left_on: "2026-11-03", notice_on: "2026-11-05", items: [
    i("2026-09-09", "order", "Language course", 31_000, "paid"), i("2026-10-20", "claim", "Violin rental", 9_500, "approved")] },
  { ...DAY, id: "L-2030", left_on: "2026-11-01", notice_on: "2026-11-03", items: [
    i("2026-09-02", "order", "Full math program", 41_912, "paid")] },
];

async function insertCase(c: Client, ws: string, n: NewCase): Promise<void> {
  await c.query(
    `INSERT INTO desk.cases (ws, id, program, rule, term_start, term_end, count_day, released, left_on, notice_on)
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)`,
    [ws, n.id, n.program, n.rule, n.term_start, n.term_end, n.count_day, n.released, n.left_on, n.notice_on]);
  await move(c, ws, n.id, "release", "Learning funds for the term", "district", "wallet", n.released);
  for (const x of n.items) {
    const { rows } = await c.query("INSERT INTO desk.items (ws, case_id, kind, what, amount, bought_on, state) VALUES ($1, $2, $3, $4, $5, $6, $7) RETURNING id",
      [ws, n.id, x.kind, x.what, x.amount, x.bought_on, x.state]);
    const id = rows[0].id;
    if (x.kind === "renewal" || ["cancelled", "declined", "stopped"].includes(x.state)) continue;
    await move(c, ws, n.id, `hold:${id}`, `Set aside: ${x.what}`, "wallet", "held", x.amount);
    if (x.state === "paid") await move(c, ws, n.id, `paid:${id}`, `Paid: ${x.what}`, "held", "spent", x.amount);
    if (x.state === "ordered") await c.query("INSERT INTO vendor.orders (ws, item_id, state) VALUES ($1, $2, $3)", [ws, id, x.vendor ?? "packing"]);
    if (x.state === "sent") {
      const p = await c.query("INSERT INTO bank.payments (ws, key, payee, amount) VALUES ($1, $2, 'family', $3) RETURNING id", [ws, `${n.id}:pay:${id}`, x.amount]);
      await c.query("INSERT INTO bank.requests (ws, key, payment_id, repeated) VALUES ($1, $2, $3, false)", [ws, `${n.id}:pay:${id}`, p.rows[0].id]);
    }
  }
  await say(c, ws, n.id, "District", `Sent notice: the learner left on ${n.left_on}. The notice came ${daysBetween(n.left_on, n.notice_on)} days later.`);
}

async function wipe(c: Client, ids: string[]): Promise<void> {
  if (!ids.length) return;
  await c.query("SELECT set_config('desk.purge', 'on', true)");
  await c.query("DELETE FROM desk.entries WHERE ws = ANY($1)", [ids]);
  await c.query("DELETE FROM desk.workspaces WHERE id = ANY($1)", [ids]);
  await c.query("DELETE FROM vendor.orders WHERE ws = ANY($1)", [ids]);
  await c.query("DELETE FROM bank.payments WHERE ws = ANY($1)", [ids]);
}

export async function createWorkspace(replace?: string): Promise<string> {
  const ws = randomUUID();
  await tx(async (c) => {
    const old = await c.query("SELECT id FROM desk.workspaces WHERE seen_at < now() - interval '6 hours' OR id = $1 OR id IN (SELECT id FROM desk.workspaces ORDER BY seen_at DESC OFFSET 200)", [replace ?? null]);
    await wipe(c, old.rows.map((r) => r.id));
    await c.query("INSERT INTO desk.workspaces (id) VALUES ($1)", [ws]);
    for (const n of SAMPLE) await insertCase(c, ws, n);
  });
  await settleWithinLimit(ws);
  return ws;
}

export const touch = (ws: string): Promise<boolean> =>
  tx(async (c) => Boolean((await c.query("UPDATE desk.workspaces SET seen_at = now() WHERE id = $1", [ws])).rowCount));

export const setLimit = (ws: string, cents: number) => tx((c) => c.query("UPDATE desk.workspaces SET auto_limit = $2 WHERE id = $1", [ws, cents]));

export interface CaseView extends Omit<CaseRow, "ws" | "worker" | "lease_until"> { plan: Plan; person: string | null }
const view = ({ row, plan }: { row: CaseRow; items: Item[]; plan: Plan }): CaseView => {
  const { ws: _ws, worker: _worker, lease_until: _lease, ...rest } = row;
  return { ...rest, plan, person: whyPerson(plan, row.auto_limit) };
};

export const list = (ws: string): Promise<{ limit: number; cases: CaseView[] }> => tx(async (c) => {
  const { rows } = await c.query("SELECT c.id, w.auto_limit FROM desk.workspaces w LEFT JOIN desk.cases c ON c.ws = w.id WHERE w.id = $1 ORDER BY c.id", [ws]);
  const cases: CaseView[] = [];
  for (const r of rows) if (r.id) cases.push(view(await load(c, ws, r.id)));
  return { limit: rows[0]?.auto_limit ?? 0, cases };
});

export interface Journal { id: number; key: string; memo: string; at: string; from: string; to: string; amount: number }
export interface Detail {
  case: CaseView; balances: Record<string, number>; journals: Journal[]; steps: { key: string; detail: string; at: string }[];
  events: { at: string; who: string; what: string }[]; bank: { key: string; payee: string; amount: number; payment: number; repeated: boolean }[];
  checks: { name: string; ok: boolean }[];
}

export const detail = (ws: string, id: string): Promise<Detail> => tx(async (c) => {
  await c.query("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY");
  const all = await load(c, ws, id);
  const at = [ws, id];
  const balances = Object.fromEntries((await c.query("SELECT name, balance FROM desk.accounts WHERE ws = $1 AND case_id = $2", at)).rows.map((r) => [r.name, r.balance]));
  const journals = (await c.query(
    `SELECT j.id, j.key, j.memo, j.at, a.account AS "from", b.account AS "to", b.amount FROM desk.journals j
       JOIN desk.entries a ON a.journal_id = j.id AND a.amount < 0 JOIN desk.entries b ON b.journal_id = j.id AND b.amount > 0
      WHERE j.ws = $1 AND j.case_id = $2 ORDER BY j.id`, at)).rows;
  const steps = (await c.query("SELECT key, detail, done_at AS at FROM desk.steps WHERE ws = $1 AND case_id = $2 ORDER BY done_at, key", at)).rows;
  const events = (await c.query("SELECT at, who, what FROM desk.events WHERE ws = $1 AND case_id = $2 ORDER BY id", at)).rows;
  const bank = (await c.query(
    `SELECT r.key, p.payee, p.amount, p.id AS payment, r.repeated FROM bank.requests r JOIN bank.payments p ON p.id = r.payment_id
      WHERE r.ws = $1 AND starts_with(r.key, $2 || ':') ORDER BY r.id`, at)).rows;
  const { rows: [t] } = await c.query(
    `SELECT NOT EXISTS (SELECT 1 FROM desk.entries WHERE ws = $1 AND case_id = $2 GROUP BY journal_id HAVING sum(amount) <> 0) AS balanced,
            NOT EXISTS (SELECT 1 FROM desk.accounts a WHERE ws = $1 AND case_id = $2
                         AND balance <> (SELECT coalesce(sum(amount), 0) FROM desk.entries e WHERE e.ws = $1 AND e.case_id = $2 AND e.account = a.name)) AS recount,
            NOT EXISTS (SELECT 1 FROM desk.accounts WHERE ws = $1 AND case_id = $2 AND name IN ('wallet', 'held') AND balance <> 0) AS empty,
            NOT EXISTS (
              SELECT 1 FROM (SELECT j.key, e.amount FROM desk.journals j JOIN desk.entries e ON e.journal_id = j.id AND e.amount > 0
                              WHERE j.ws = $1 AND j.case_id = $2 AND (j.key = 'back' OR starts_with(j.key, 'pay:'))) l
              FULL JOIN (SELECT substr(key, length($2) + 2) AS key, amount FROM bank.payments WHERE ws = $1 AND starts_with(key, $2 || ':')) b
                ON b.key = l.key WHERE l.amount IS DISTINCT FROM b.amount) AS matched`, at);
  const checks = [{ name: "Every booking adds up to zero", ok: t.balanced }, { name: "Every balance equals the sum of its bookings", ok: t.recount }];
  if (all.row.status === "settled") checks.push({ name: "Nothing is left in the wallet or set aside", ok: t.empty }, { name: "Each settlement payment is at the bank once, with the same amount", ok: t.matched });
  return { case: view(all), balances, journals, steps, events, bank, checks };
});

const RULES: Rule[] = ["by_day", "count_day", "by_month"];
const STATES: Record<Kind, State[]> = { order: ["paid", "ordered", "shipped"], claim: ["paid", "sent", "review", "approved"], renewal: ["active"] };

function day(v: unknown, name: string): string {
  if (typeof v !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(v) || Number.isNaN(Date.parse(v)) || new Date(`${v}T00:00:00Z`).toISOString().slice(0, 10) !== v) {
    throw new Refusal(`${name} is not a date like 2026-10-19.`, 422);
  }
  return v;
}
function cents(v: string, name: string): number {
  const t = v.trim().replace(/^\$/, "");
  if (!/^\d{1,6}(\.\d{1,2})?$/.test(t) || Number(t) === 0) throw new Refusal(`${name} is not an amount like 145.50.`, 422);
  return Math.round(Number(t) * 100);
}

/** Reads the reader's own case. Activity is one line per item: date, kind, what, amount, state. */
export function readCase(b: Record<string, unknown>): NewCase {
  const rule = b.rule as Rule;
  if (!RULES.includes(rule)) throw new Refusal("Choose how the program earns the money.", 422);
  const n = { rule, term_start: day(b.term_start, "Term start"), term_end: day(b.term_end, "Term end"), count_day: rule === "count_day" ? day(b.count_day, "Count day") : null,
    released: cents(String(b.released ?? ""), "Money released"), left_on: day(b.left_on, "Left on"), notice_on: day(b.notice_on, "Notice came on") };
  const length = daysBetween(n.term_start, n.term_end);
  if (length < 1 || length > 730) throw new Refusal("The term must end after it starts, within two years.", 422);
  if (n.count_day && (n.count_day < n.term_start || n.count_day > n.term_end)) throw new Refusal("The count day must lie inside the term.", 422);
  if (n.notice_on < n.left_on) throw new Refusal("The notice cannot come before the day the learner left.", 422);
  const lines = String(b.activity ?? "").split(/\r?\n/).map((l, k) => [k + 1, l.trim()] as const).filter(([, l]) => l);
  if (lines.length > 60) throw new Refusal("At most 60 lines of activity.", 422);
  const items = lines.map(([k, l]): NewItem => {
    const p = l.split(",").map((x) => x.trim());
    if (p.length !== 5) throw new Refusal(`Activity line ${k} needs five parts: date, kind, what, amount, state.`, 422);
    const kind = p[1].toLowerCase() as Kind, state = p[3 + 1].toLowerCase() as State;
    if (!Object.hasOwn(STATES, kind)) throw new Refusal(`Activity line ${k}: kind must be order, claim or renewal.`, 422);
    if (!STATES[kind].includes(state)) throw new Refusal(`Activity line ${k}: the state of ${kind === "order" ? "an order" : `a ${kind}`} is ${STATES[kind].join(", ")}.`, 422);
    if (!p[2]) throw new Refusal(`Activity line ${k} does not say what was bought.`, 422);
    return { bought_on: day(p[0], `Activity line ${k}: the first part`), kind, what: p[2].slice(0, 80), amount: cents(p[3], `Activity line ${k}: the fourth part`), state };
  });
  const used = items.filter((x) => x.kind !== "renewal").reduce((a, x) => a + x.amount, 0);
  if (used > n.released) throw new Refusal(`The activity adds up to ${usd(used)}, but only ${usd(n.released)} was released.`, 422);
  return { ...n, id: "", program: { by_day: "Your case, by day", count_day: "Your case, count day", by_month: "Your case, by month" }[rule], items };
}

export const addCase = (ws: string, n: NewCase): Promise<string> => tx(async (c) => {
  await c.query("SELECT 1 FROM desk.workspaces WHERE id = $1 FOR UPDATE", [ws]);
  const { rows } = await c.query("SELECT count(*)::int AS n FROM desk.cases WHERE ws = $1 AND starts_with(id, 'L-9')", [ws]);
  if (rows[0].n >= 20) throw new Refusal("That is 20 cases of your own. Reset the sample data to start again.");
  const id = `L-${9001 + rows[0].n}`;
  await insertCase(c, ws, { ...n, id });
  return id;
});
