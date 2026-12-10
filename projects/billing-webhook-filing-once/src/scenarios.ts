import type { PGlite } from "@electric-sql/pglite";
import { resetDb } from "./db.ts";
import { Engine, sign, type BillingEvent } from "./engine.ts";

export const SAMPLE: BillingEvent = {
  id: "evt_001",
  type: "billing.period.closed",
  merchant: "Juniper Supply Co",
  state: "CA",
  period: "2026-11",
  tax_cents: 184_250,
  tax_id: "CA-4471-0098",
};

async function deliver(engine: Engine, event: Partial<BillingEvent> = {}, signature?: string) {
  const body = JSON.stringify({ ...SAMPLE, ...event });
  return engine.receive(body, signature ?? sign(body));
}

export type Scenario = { id: string; title: string; story: string; expected: number; run: (e: Engine) => Promise<void> };

export const SCENARIOS: Scenario[] = [
  {
    id: "replay",
    title: "Replay the webhook",
    story: "The billing platform delivers the same event three times.",
    expected: 1,
    run: async (e) => {
      for (let i = 0; i < 3; i++) await deliver(e);
      await e.drain();
    },
  },
  {
    id: "new-id",
    title: "Resend under a new event id",
    story: "A resync sends the same month again as a new event, so event-id dedupe alone would miss it.",
    expected: 1,
    run: async (e) => {
      await deliver(e);
      await e.drain();
      await deliver(e, { id: "evt_002" });
      await e.drain();
    },
  },
  {
    id: "outage",
    title: "Tax authority is down",
    story: "The first two submissions get a 503. The queue backs off and tries again.",
    expected: 1,
    run: async (e) => {
      e.faults = ["down", "down"];
      await deliver(e);
      await e.drain();
    },
  },
  {
    id: "lost-reply",
    title: "Reply gets lost",
    story: "The authority accepts the return, but the answer never arrives. The worker has to retry blind.",
    expected: 1,
    run: async (e) => {
      e.faults = ["lost_reply"];
      await deliver(e);
      await e.drain();
    },
  },
  {
    id: "crash",
    title: "Worker crashes mid-filing",
    story: "The worker dies after the authority accepted, before it saved that. Another worker picks the job up when the lease ends.",
    expected: 1,
    run: async (e) => {
      e.faults = ["crash"];
      await deliver(e);
      await e.drain();
    },
  },
  {
    id: "changed",
    title: "Amount changes after filing",
    story: "A late invoice changes November's tax. It must not file a second return; it is flagged for an amendment.",
    expected: 1,
    run: async (e) => {
      await deliver(e);
      await e.drain();
      await deliver(e, { id: "evt_003", tax_cents: 191_000 });
      await e.drain();
    },
  },
  {
    id: "forged",
    title: "Forged webhook",
    story: "Someone posts an event with a wrong signature.",
    expected: 0,
    run: async (e) => {
      await deliver(e, {}, "0".repeat(64));
      await e.drain();
    },
  },
  {
    id: "bad-data",
    title: "Bad tax id",
    story: "The billing system sends a malformed tax id. Retrying cannot help, so it goes to the dead-letter list for triage.",
    expected: 0,
    run: async (e) => {
      await deliver(e, { tax_id: "4471 0098" });
      await e.drain();
    },
  },
];

export async function runScenario(db: PGlite, id: string, safe: boolean) {
  const scenario = SCENARIOS.find((s) => s.id === id);
  if (!scenario) return null;
  await resetDb(db);
  const engine = new Engine(db, safe);
  await scenario.run(engine);
  const returns = await engine.returnsAtAuthority();
  return {
    engine,
    result: {
      id,
      safe,
      expected: scenario.expected,
      returns,
      correct: returns === scenario.expected,
      filings: await engine.filings(),
      trace: (await db.query("select at, actor, event, detail from trace order by seq")).rows,
    },
  };
}
