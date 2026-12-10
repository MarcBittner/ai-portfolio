import type { PGlite } from "@electric-sql/pglite";
import { reset, type Space } from "./db.ts";
import { Engine, type Installment, type Status } from "./engine.ts";

export const SAMPLE: Installment = { id: "inst-2", student: "Maya R.", label: "Fall tuition, payment 2 of 4", amount_cents: 212500, due: "Oct 15" };

type Expected = { charges: number; posted_cents: number; status: Status };
export type Scenario = { id: string; title: string; story: string; expected: Expected; run: (e: Engine) => Promise<void> };

const paidOnce: Expected = { charges: 1, posted_cents: SAMPLE.amount_cents, status: "paid" };
const pay = (e: Engine) => e.charge(SAMPLE.id, SAMPLE.amount_cents);

export const SCENARIOS: Scenario[] = [
  {
    id: "retried-webhook",
    title: "Webhook retried",
    story: "The processor did not hear our reply in time, so it sends “payment succeeded” three times.",
    expected: paidOnce,
    run: async (e) => {
      const evt = await pay(e);
      for (let i = 0; i < 3; i++) await e.deliver(evt);
    },
  },
  {
    id: "lost-reply",
    title: "Charge times out",
    story: "The card is charged but the reply is lost, so our service sends the charge request again.",
    expected: paidOnce,
    run: async (e) => {
      const first = await pay(e);
      await e.log("service", "timed out waiting for the processor", "retrying the charge");
      const again = await pay(e);
      await e.deliver(first);
      await e.deliver(again);
    },
  },
  {
    id: "double-click",
    title: "Student clicks Pay twice",
    story: "A slow phone connection, and Maya taps Pay a second time.",
    expected: paidOnce,
    run: async (e) => {
      const a = await pay(e);
      const b = await pay(e);
      await e.deliver(a);
      await e.deliver(b);
    },
  },
  {
    id: "new-event-id",
    title: "Same payment, new event id",
    story: "The processor replays yesterday's events and gives the same payment a new event id.",
    expected: paidOnce,
    run: async (e) => {
      const evt = await pay(e);
      await e.deliver(evt);
      await e.deliver({ ...evt, id: `${evt.id}_replay` });
    },
  },
  {
    id: "refund-first",
    title: "Refund arrives first",
    story: "Maya drops a class and is refunded. The refund event arrives before the payment event.",
    expected: { charges: 1, posted_cents: 0, status: "refunded" },
    run: async (e) => {
      const paid = await pay(e);
      const refunded = await e.refund(paid);
      await e.deliver(refunded);
      await e.deliver(paid);
    },
  },
  {
    id: "forged",
    title: "Forged webhook",
    story: "Someone posts a fake “payment succeeded” with a made-up signature. No card was charged.",
    expected: { charges: 0, posted_cents: 0, status: "due" },
    run: async (e) => {
      await e.receive(JSON.stringify({ id: "evt_fake", type: "payment.succeeded", ref: "ch_fake", installment: SAMPLE.id, amount_cents: SAMPLE.amount_cents }), "not-a-signature");
    },
  },
];

export async function runScenario(db: PGlite, id: string, safe: boolean, space: Space = "plan") {
  const scenario = SCENARIOS.find((s) => s.id === id);
  if (!scenario) return null;
  await reset(db, space);
  const engine = new Engine(db, space, safe);
  await engine.addInstallment(SAMPLE);
  await scenario.run(engine);
  const actual = await engine.account(SAMPLE.id);
  const x = scenario.expected;
  const correct = actual.charges === x.charges && actual.posted_cents === x.posted_cents && actual.status === x.status;
  return { engine, result: { id, safe, installment: SAMPLE, actual, expected: x, correct, trace: await engine.trace() } };
}
