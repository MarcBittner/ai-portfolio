/** Settles one case step by step. Every step is written down, so any worker can take over after any other one died. */
import { randomUUID } from "node:crypto";
import { tx, type Client } from "./db";
import { bankKnows, bankPay, vendorCancel } from "./outside";
import { date, makePlan, usd, whyPerson, type Cover, type Item, type Line, type Plan, type Term } from "./plan";

export const LEASE_SECONDS = 4;
export const TODAY = "2026-11-12";
const REASON = 15;

/** A refusal the reader can act on. */
export class Refusal extends Error {
  constructor(message: string, readonly status: 404 | 409 | 422 = 409) { super(message); }
}
/** The worker is gone. Nothing after this point runs, and nobody has been told. */
class Cut extends Error {}
class Paused extends Error {}

export interface CaseRow extends Term {
  ws: string; id: string; program: string; status: "open" | "running" | "paused" | "settled"; version: number; cover: Cover | null;
  note: string | null; approved_shortfall: number | null; approved_by: string | null; worker: string | null;
  lease_until: Date | null; lease_left: number; settled_at: Date | null; auto_limit: number;
}
type Account = "district" | "wallet" | "held" | "spent" | "program_cost" | "family_owes";

export async function load(c: Client, ws: string, id: string, lock = false): Promise<{ row: CaseRow; items: Item[]; plan: Plan }> {
  const { rows } = await c.query(
    `SELECT c.*, w.auto_limit, coalesce(greatest(0, extract(epoch FROM c.lease_until - clock_timestamp())), 0)::float AS lease_left
       FROM desk.cases c JOIN desk.workspaces w ON w.id = c.ws WHERE c.ws = $1 AND c.id = $2 ${lock ? "FOR UPDATE OF c" : ""}`, [ws, id]);
  if (!rows[0]) throw new Refusal(`There is no case ${id} here.`, 404);
  const items = (await c.query("SELECT id, kind, what, amount, bought_on, state FROM desk.items WHERE ws = $1 AND case_id = $2 ORDER BY bought_on, id", [ws, id])).rows;
  return { row: rows[0], items, plan: makePlan(rows[0], items) };
}

export async function move(c: Client, ws: string, id: string, key: string, memo: string, from: Account, to: Account, amount: number): Promise<void> {
  if (amount === 0) return;
  const { rows } = await c.query("INSERT INTO desk.journals (ws, case_id, key, memo) VALUES ($1, $2, $3, $4) RETURNING id", [ws, id, key, memo]);
  await c.query("INSERT INTO desk.accounts (ws, case_id, name) VALUES ($1, $2, $3), ($1, $2, $4) ON CONFLICT DO NOTHING", [ws, id, from, to]);
  await c.query("INSERT INTO desk.entries (journal_id, ws, case_id, account, amount) VALUES ($1, $2, $3, $4, $5), ($1, $2, $3, $6, $7)",
    [rows[0].id, ws, id, from, -amount, to, amount]);
}

export const say = (c: Client, ws: string, id: string, who: string, what: string) =>
  c.query("INSERT INTO desk.events (ws, case_id, who, what) VALUES ($1, $2, $3, $4)", [ws, id, who, what]);

export interface Approval { version: number; cover: Cover | null; note?: string; who: string; auto?: boolean }

/** Checks the approval against the case as it is now, and hands the case to one worker. */
export function approve(ws: string, id: string, a: Approval): Promise<string> {
  return tx(async (c) => {
    const { row, plan } = await load(c, ws, id, true);
    if (row.status === "running") throw new Refusal("A worker is already settling this case.");
    if (row.status === "settled") throw new Refusal("This case is already settled.");
    if (row.version !== a.version) {
      const last = await c.query("SELECT what FROM desk.events WHERE ws = $1 AND case_id = $2 ORDER BY id DESC LIMIT 1", [ws, id]);
      throw new Refusal(`The case changed while you were looking at it: ${last.rows[0]?.what ?? "see its history."} Nothing was approved. Check the new numbers.`);
    }
    const choice = plan.choices.find((x) => x.id === a.cover);
    if (plan.shortfall > 0 && !choice) throw new Refusal("Choose who covers the gap first.", 422);
    const note = (a.note ?? "").trim();
    if (!a.auto && choice && choice.program > row.auto_limit && note.length < REASON) {
      throw new Refusal(`The program would pay ${usd(choice.program)}, more than ${usd(row.auto_limit)}. Write a reason of at least ${REASON} characters.`, 422);
    }
    const worker = randomUUID();
    await c.query(
      `UPDATE desk.cases SET status = 'running', cover = $3, note = $4, approved_shortfall = $5, approved_by = $6, worker = $7,
              lease_until = clock_timestamp() + make_interval(secs => $8) WHERE ws = $1 AND id = $2`,
      [ws, id, choice?.id ?? null, note || null, plan.shortfall, a.auto ? "desk" : "person", worker, LEASE_SECONDS]);
    await say(c, ws, id, a.who, choice ? `Approved. Gap ${usd(plan.shortfall)}: program ${usd(choice.program)}, family ${usd(choice.family)}.${note ? ` Reason: ${note}` : ""}`
      : "Approved. No gap to cover.");
    return worker;
  });
}

/** Takes over from a worker that stopped renewing its lease. */
export function takeOver(ws: string, id: string): Promise<string> {
  return tx(async (c) => {
    const { row } = await load(c, ws, id, true);
    if (row.status !== "running") throw new Refusal("There is no stopped worker on this case.");
    if (row.lease_left > 0) throw new Refusal(`The last worker may still be alive. Its lease ends in ${Math.ceil(row.lease_left)} s.`);
    const worker = randomUUID();
    await c.query("UPDATE desk.cases SET worker = $3, lease_until = clock_timestamp() + make_interval(secs => $4) WHERE ws = $1 AND id = $2", [ws, id, worker, LEASE_SECONDS]);
    await say(c, ws, id, "Worker", "A new worker took over. It skips every step that is written down.");
    return worker;
  });
}

/** Runs one step at most once. The case row is locked, so a worker that lost its lease finds out here and stops. */
function step(ws: string, id: string, worker: string, key: string, work: (c: Client, now: Awaited<ReturnType<typeof load>>) => Promise<string>): Promise<void> {
  return tx(async (c) => {
    const now = await load(c, ws, id, true);
    if (now.row.worker !== worker || now.row.status !== "running") throw new Cut("Another worker has this case.");
    const done = await c.query("SELECT 1 FROM desk.steps WHERE ws = $1 AND case_id = $2 AND key = $3", [ws, id, key]);
    if (done.rowCount) return;
    const detail = await work(c, now);
    await c.query("INSERT INTO desk.steps (ws, case_id, key, detail) VALUES ($1, $2, $3, $4)", [ws, id, key, detail]);
    await c.query("UPDATE desk.cases SET lease_until = clock_timestamp() + make_interval(secs => $3) WHERE ws = $1 AND id = $2", [ws, id, LEASE_SECONDS]);
  });
}

export type Ended = "settled" | "paused" | "cut";

/** `cut` stops this worker right after the bank has accepted its first payment, before the desk writes that down. */
export async function work(ws: string, id: string, worker: string, cut = false): Promise<Ended> {
  const bankKey = (k: string) => `${id}:${k}`;
  const pay = async (key: string, payee: string, amount: number) => {
    const r = await bankPay(ws, bankKey(key), payee, amount);
    if (cut) throw new Cut("plug pulled");
    return r;
  };
  const state = (c: Client, item: number, to: string) => c.query("UPDATE desk.items SET state = $3 WHERE ws = $1 AND id = $2", [ws, item, to]);
  const each = async (action: Line["action"], fn: (l: Line) => Promise<void>) => {
    const { plan } = await tx((c) => load(c, ws, id));
    for (const l of plan.lines.filter((x) => x.action === action)) await fn(l);
  };

  try {
    await step(ws, id, worker, "close", async () => "Wallet closed to new spending");
    await each("stop", (l) => step(ws, id, worker, `stop:${l.id}`, async (c) => {
      await state(c, l.id, "stopped");
      return `Stopped the renewal of ${l.what}`;
    }));
    await each("decline", (l) => step(ws, id, worker, `decline:${l.id}`, async (c) => {
      await move(c, ws, id, `decline:${l.id}`, `Claim declined: ${l.what}`, "held", "wallet", l.amount);
      await state(c, l.id, "declined");
      return `Declined the claim for ${l.what}, ${usd(l.amount)} back in the wallet`;
    }));
    await each("cancel", async (l) => {
      const answer = await vendorCancel(ws, l.id);
      if (answer === "shipped") await surprise(ws, id, worker, l);
      else await step(ws, id, worker, `cancel:${l.id}`, async (c) => {
        await move(c, ws, id, `cancel:${l.id}`, `Order cancelled: ${l.what}`, "held", "wallet", l.amount);
        await state(c, l.id, "cancelled");
        return `Cancelled the order for ${l.what}, ${usd(l.amount)} back in the wallet`;
      });
    });
    await each("wait", async (l) => {
      const payment = await bankKnows(ws, bankKey(`pay:${l.id}`));
      if (payment === null) throw new Refusal(`The bank does not know the payment for ${l.what}. Someone must call the bank.`);
      await step(ws, id, worker, `pay:${l.id}`, async (c) => {
        await move(c, ws, id, `pay:${l.id}`, `Paid before the notice was handled: ${l.what}`, "held", "spent", l.amount);
        await state(c, l.id, "paid");
        return `The bank confirmed payment ${payment} for ${l.what}, ${usd(l.amount)}`;
      });
    });
    await each("pay", async (l) => {
      const r = await pay(`pay:${l.id}`, l.kind === "order" ? "vendor" : "family", l.amount);
      await step(ws, id, worker, `pay:${l.id}`, async (c) => {
        await move(c, ws, id, `pay:${l.id}`, `Paid: ${l.what}`, "held", "spent", l.amount);
        await state(c, l.id, "paid");
        return `Paid ${usd(l.amount)} for ${l.what}${r.repeated ? `. The bank had it already, payment ${r.payment}, and did not pay again` : ""}`;
      });
    });
    await step(ws, id, worker, "cover", async (c, { row, plan }) => {
      const choice = plan.choices.find((x) => x.id === row.cover);
      if (!choice) return "No gap to cover";
      await move(c, ws, id, "cover:program", "The program covers its part of the gap", "program_cost", "wallet", choice.program);
      await move(c, ws, id, "cover:family", "The family is billed for its part", "family_owes", "wallet", choice.family);
      return `Covered the gap: program ${usd(choice.program)}, family ${usd(choice.family)}`;
    });
    const { plan } = await tx((c) => load(c, ws, id));
    if (plan.back > 0) await pay("back", "district", plan.back);
    await step(ws, id, worker, "back", async (c) => {
      await move(c, ws, id, "back", "Unearned and unspent money back to the district", "wallet", "district", plan.back);
      return `Sent ${usd(plan.back)} back to the district`;
    });
    await step(ws, id, worker, "settled", async (c) => {
      await c.query("UPDATE desk.cases SET status = 'settled', settled_at = clock_timestamp(), version = version + 1 WHERE ws = $1 AND id = $2", [ws, id]);
      await say(c, ws, id, "Worker", "Settled. The wallet is empty.");
      return "Wallet empty, case settled";
    });
    return "settled";
  } catch (e) {
    if (e instanceof Paused) return "paused";
    if (e instanceof Cut) return "cut";
    // Give the case back to people instead of leaving it to time out.
    await tx(async (c) => {
      const { rowCount } = await c.query("UPDATE desk.cases SET status = 'paused', worker = NULL WHERE ws = $1 AND id = $2 AND worker = $3", [ws, id, worker]);
      if (rowCount) await say(c, ws, id, "Worker", `Stopped: ${e instanceof Refusal ? e.message : "an unexpected error."}`);
    });
    if (e instanceof Refusal) return "paused";
    throw e;
  }
}

/** The vendor shipped after all. Go on only if that still fits what was approved. */
async function surprise(ws: string, id: string, worker: string, l: Line): Promise<void> {
  const stop = await tx(async (c) => {
    const { row, plan } = await load(c, ws, id, true);
    if (row.worker !== worker) throw new Cut("Another worker has this case.");
    await c.query("UPDATE desk.items SET state = 'shipped' WHERE ws = $1 AND id = $2", [ws, l.id]);
    const { plan: next } = await load(c, ws, id);
    const fits = row.approved_by === "desk" ? whyPerson(next, row.auto_limit) === null : next.shortfall <= row.approved_shortfall!;
    await c.query("UPDATE desk.cases SET version = version + 1, status = $3 WHERE ws = $1 AND id = $2", [ws, id, fits ? "running" : "paused"]);
    await say(c, ws, id, "Vendor", `Cannot cancel ${l.what}: it has shipped. The gap goes from ${usd(plan.shortfall)} to ${usd(next.shortfall)}.${fits ? "" : " The approval does not cover that, so the worker stopped."}`);
    return !fits;
  });
  if (stop) throw new Paused();
}

/** The family uses the wallet while the desk is still thinking. */
export function spend(ws: string, id: string, amount: number): Promise<void> {
  return tx(async (c) => {
    const { row } = await load(c, ws, id, true);
    if (row.status !== "open" && row.status !== "paused") throw new Refusal("The wallet refused the purchase: it is closed.");
    const closed = await c.query("SELECT 1 FROM desk.steps WHERE ws = $1 AND case_id = $2 AND key = 'close'", [ws, id]);
    if (closed.rowCount) throw new Refusal("The wallet refused the purchase: it is closed.");
    const { rows } = await c.query("SELECT balance FROM desk.accounts WHERE ws = $1 AND case_id = $2 AND name = 'wallet'", [ws, id]);
    if ((rows[0]?.balance ?? 0) < amount) throw new Refusal(`The wallet refused the purchase: only ${usd(rows[0]?.balance ?? 0)} is free.`);
    const on = row.notice_on > TODAY ? row.notice_on : TODAY;
    const item = await c.query("INSERT INTO desk.items (ws, case_id, kind, what, amount, bought_on, state) VALUES ($1, $2, 'claim', 'Store purchase', $3, $4, 'paid') RETURNING id", [ws, id, amount, on]);
    await move(c, ws, id, `spend:${item.rows[0].id}`, "Store purchase", "wallet", "spent", amount);
    await c.query("UPDATE desk.cases SET version = version + 1 WHERE ws = $1 AND id = $2", [ws, id]);
    await say(c, ws, id, "Family", `Spent ${usd(amount)} from the wallet on ${date(on)}.`);
  });
}

/** Settles every open case that leaves nothing to judge. */
export async function settleWithinLimit(ws: string): Promise<number> {
  const open = await tx(async (c) => {
    const { rows } = await c.query("SELECT id FROM desk.cases WHERE ws = $1 AND status = 'open' ORDER BY id", [ws]);
    const out = [];
    for (const { id } of rows) {
      const { row, plan } = await load(c, ws, id);
      if (whyPerson(plan, row.auto_limit) === null) out.push({ id: id as string, version: row.version, cover: plan.shortfall ? ("program" as const) : null });
    }
    return out;
  });
  let n = 0;
  for (const o of open) {
    try {
      const worker = await approve(ws, o.id, { version: o.version, cover: o.cover, who: "Desk", auto: true });
      if ((await work(ws, o.id, worker)) === "settled") n++;
    } catch (e) {
      if (!(e instanceof Refusal)) throw e; // someone else took the case in the meantime
    }
  }
  return n;
}
