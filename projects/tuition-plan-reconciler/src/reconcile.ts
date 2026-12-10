import type { PGlite } from "@electric-sql/pglite";
import { reset } from "./db.ts";
import { Engine, money, type Txn } from "./engine.ts";

export const ACTIONS = ["replay_event", "post_to_school", "no_action", "escalate"] as const;
export type Action = (typeof ACTIONS)[number];

export type Cause = "missed_payment" | "missed_refund" | "school_post_failed" | "settles_tomorrow" | "no_payment_behind_it" | "processor_fees" | "unknown";

export type Difference = {
  key: string;
  cause: Cause;
  title: string;
  student: string;
  amount_cents: number;
  effect_cents: number;
  seen: { processor: boolean; bank: boolean; ledger: boolean; school: boolean };
  fix: Action;
  escalated: boolean;
};

const STUDENTS: [string, string, number][] = [
  ["a1", "Maya R.", 212500],
  ["a2", "Devon K.", 184000],
  ["a3", "Priya S.", 212500],
  ["a4", "Luis O.", 96000],
  ["a5", "Hannah W.", 148500],
  ["a6", "Omar F.", 212500],
  ["a7", "Grace T.", 75000],
  ["a8", "Noah B.", 120000],
];
const CARD_FEE = 3000;
const BANK_FEE = 80;

/** One day of made-up activity with five things wrong in it. */
export async function seedDay(db: PGlite): Promise<Engine> {
  await reset(db, "day");
  const e = new Engine(db, "day", true);
  for (const [id, student, cents] of STUDENTS) await e.addInstallment({ id, student, label: "Fall tuition", amount_cents: cents, due: "Oct 15" });
  const amount = (id: string) => STUDENTS.find((s) => s[0] === id)![2];
  const pay = (id: string, fee: number, settled = true) => e.charge(id, amount(id), { fee, settled });

  for (const [id, fee] of [["a1", CARD_FEE], ["a2", BANK_FEE], ["a3", BANK_FEE]] as const) await e.deliver(await pay(id, fee));
  await pay("a4", BANK_FEE);
  const a5 = await pay("a5", CARD_FEE);
  await e.deliver(a5);
  await db.query("delete from day.school where ref = $1", [a5.ref]);
  const a6 = await pay("a6", BANK_FEE);
  await e.deliver(a6);
  for (const t of ["processor_txns", "ledger", "school"]) await db.query(`update day.${t} set day = 'earlier' where ref = $1`, [a6.ref]);
  await e.refund(a6);
  await e.deliver(await pay("a7", BANK_FEE, false));
  await db.query("insert into day.school (dedupe_key, ref, installment_id, amount_cents, entered_by) values ('manual-17','manual-17','a8',$1,'front office')", [amount("a8")]);
  await db.query("truncate day.trace restart identity");
  return e;
}

export async function reconcile(db: PGlite, escalated: Set<string> = new Set()) {
  const rows = async <T>(sql: string) => (await db.query<T>(sql)).rows;
  const txns = await rows<Txn & { student: string }>("select t.*, i.student from day.processor_txns t join day.installments i on i.id = t.installment_id where t.day = 'today' order by t.ref");
  const ledger = new Set((await rows<{ ref: string }>("select ref from day.ledger")).map((r) => r.ref));
  const school = await rows<{ ref: string; amount_cents: number; student: string }>(
    "select s.ref, s.amount_cents, i.student from day.school s join day.installments i on i.id = s.installment_id where s.day = 'today' order by s.ref",
  );
  const inSchool = new Map(school.map((r) => [r.ref, r.amount_cents]));

  const settled = txns.filter((t) => t.settled);
  const fees = settled.reduce((n, t) => n + t.fee_cents, 0);
  const bank_cents = settled.reduce((n, t) => n + t.amount_cents - t.fee_cents, 0);
  const school_cents = school.reduce((n, r) => n + r.amount_cents, 0);

  const found: Omit<Difference, "escalated">[] = [];
  const add = (key: string, cause: Cause, title: string, student: string, amount: number, effect: number, seen: Difference["seen"], fix: Action) =>
    found.push({ key, cause, title, student, amount_cents: amount, effect_cents: effect, seen, fix });

  for (const t of txns) {
    const seen = { processor: true, bank: t.settled, ledger: ledger.has(t.ref), school: inSchool.has(t.ref) };
    const a = t.amount_cents;
    if (seen.bank && !seen.ledger && !seen.school)
      add(t.ref, t.kind === "refund" ? "missed_refund" : "missed_payment", t.kind === "refund" ? "Refund never reached us" : "Payment webhook never arrived", t.student, a, -a, seen, "replay_event");
    else if (seen.bank && seen.ledger && !seen.school) add(t.ref, "school_post_failed", "School system did not take the posting", t.student, a, -a, seen, "post_to_school");
    else if (!seen.bank && seen.ledger && seen.school) add(t.ref, "settles_tomorrow", "Paid after the bank cutoff", t.student, a, a, seen, "no_action");
    else if (!(seen.bank && seen.ledger && seen.school) && !(!seen.bank && !seen.ledger && !seen.school))
      add(t.ref, "unknown", "Records disagree", t.student, a, (seen.school ? a : 0) - (seen.bank ? a : 0), seen, "escalate");
  }
  const processorRefs = new Set(txns.map((t) => t.ref));
  for (const r of school)
    if (!processorRefs.has(r.ref))
      add(r.ref, "no_payment_behind_it", "Typed into the school system, no payment behind it", r.student, r.amount_cents, r.amount_cents, { processor: false, bank: false, ledger: ledger.has(r.ref), school: true }, "escalate");
  if (fees) add("fees", "processor_fees", "Processor fees taken out of the deposit", "all students", fees, fees, { processor: true, bank: true, ledger: false, school: false }, "no_action");

  const gap_cents = school_cents - bank_cents;
  const explained_cents = found.reduce((n, d) => n + d.effect_cents, 0);
  return {
    bank_cents,
    school_cents,
    gap_cents,
    explained_cents,
    unexplained_cents: gap_cents - explained_cents,
    matched: txns.filter((t) => t.settled && ledger.has(t.ref) && inSchool.has(t.ref)).length,
    differences: found.map((d) => ({ ...d, escalated: escalated.has(d.key) })),
  };
}

/** Code decides whether an action may run for this difference. */
export function gate(d: Difference, action: Action): { allowed: boolean; why: string } {
  if (action === "escalate") return { allowed: true, why: "goes to a person in the finance office; no money record changes" };
  if (action !== d.fix) return { allowed: false, why: `the records point to “${LABEL[d.fix]}”, not “${LABEL[action]}”` };
  if (action === "replay_event") return { allowed: true, why: "re-reads the transaction from the processor and runs it through the same webhook handler, so it cannot post twice" };
  if (action === "post_to_school") return { allowed: true, why: "copies the ledger entry to the school system once, keyed by the transaction" };
  return { allowed: true, why: "expected timing or fees; nothing to change" };
}

export const LABEL: Record<Action, string> = {
  replay_event: "replay the processor event",
  post_to_school: "post it to the school system",
  no_action: "leave it, nothing is wrong",
  escalate: "send to a person",
};

export async function apply(e: Engine, d: Difference, action: Action, escalated: Set<string>): Promise<{ applied: boolean; why: string }> {
  const verdict = gate(d, action);
  if (!verdict.allowed) return { applied: false, why: verdict.why };
  if (action === "escalate") {
    escalated.add(d.key);
    return { applied: true, why: verdict.why };
  }
  if (action === "no_action") return { applied: false, why: verdict.why };
  const t = (await e.db.query<Txn>("select * from day.processor_txns where ref = $1", [d.key])).rows[0];
  if (action === "replay_event") {
    await e.deliver({ id: `evt_${t.ref}`, type: t.kind === "refund" ? "payment.refunded" : "payment.succeeded", ref: t.ref, installment: t.installment_id, amount_cents: t.amount_cents });
  } else {
    await e.db.query(
      "insert into day.school (dedupe_key, ref, installment_id, amount_cents, entered_by) values ($1,$1,$2,$3,'reconciliation') on conflict do nothing",
      [t.ref, t.installment_id, t.amount_cents],
    );
  }
  await e.log("finance officer", "approved", `${LABEL[action]} · ${d.student} ${money(d.amount_cents)}`);
  return { applied: true, why: verdict.why };
}
