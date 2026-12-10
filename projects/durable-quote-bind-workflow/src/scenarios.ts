import type { PGlite } from "@electric-sql/pglite";
import { resetDb } from "./db.ts";
import { EventChain } from "./legacy.ts";
import type { Fault } from "./providers.ts";
import type { QuoteInput } from "./rating.ts";
import { SAFE, Workflows, type Config } from "./workflow.ts";

export const SAMPLE: QuoteInput = { business: "Bright Corner Cleaning", class: "cleaning", state: "TX", revenue: 180_000, term: "month" };

export type Expect = { captured: number; refunded: number; policies: number; certificates: number; maxChargeCalls: number };
export type Scenario = { id: string; title: string; story: string; faults: Fault[]; submits: number; expect: Expect };

const BOUND: Expect = { captured: 1, refunded: 0, policies: 1, certificates: 1, maxChargeCalls: 10 };

export const SCENARIOS: Scenario[] = [
  { id: "happy", title: "Clean bind", story: "Nothing goes wrong.", faults: [], submits: 1, expect: BOUND },
  {
    id: "duplicate",
    title: "Agent sends the bind twice",
    story: "A broker's AI agent times out on its side and calls bind again with the same idempotency key.",
    faults: [],
    submits: 2,
    expect: BOUND,
  },
  {
    id: "outage",
    title: "Payment processor down",
    story: "The first two charge attempts get a 503.",
    faults: [{ at: "charge", kind: "down" }, { at: "charge", kind: "down" }],
    submits: 1,
    expect: BOUND,
  },
  {
    id: "lost-reply",
    title: "Charge reply lost",
    story: "The processor charges the card but the reply never arrives, so the caller has to retry blind.",
    faults: [{ at: "charge", kind: "lost_reply" }],
    submits: 1,
    expect: BOUND,
  },
  {
    id: "crash",
    title: "Worker crashes after charging",
    story: "The process dies after the card is charged and before anything records it.",
    faults: [{ at: "charge", kind: "crash" }],
    submits: 1,
    expect: BOUND,
  },
  {
    id: "declined",
    title: "Card declined",
    story: "The card is declined. Retrying will not change that.",
    faults: [{ at: "charge", kind: "decline" }],
    submits: 1,
    expect: { captured: 0, refunded: 0, policies: 0, certificates: 0, maxChargeCalls: 1 },
  },
  {
    id: "rejected",
    title: "Policy system rejects the bind",
    story: "The card is charged, then the policy system refuses to issue. The customer must not pay for nothing.",
    faults: [{ at: "issue", kind: "reject" }],
    submits: 1,
    expect: { captured: 0, refunded: 1, policies: 0, certificates: 0, maxChargeCalls: 10 },
  },
];

export type Outcome = {
  engine: "legacy" | "durable";
  captured: number;
  refunded: number;
  policies: number;
  certificates: number;
  chargeCalls: number;
  problems: string[];
  pass: boolean;
  trace: { at: number; actor: string; event: string; detail: string }[];
  workflow?: unknown;
};

export function problems(o: Omit<Outcome, "problems" | "pass" | "trace" | "engine">, e: Expect): string[] {
  const out: string[] = [];
  if (o.captured > 0 && o.policies === 0) out.push("customer charged with no policy and no refund");
  if (o.captured > e.captured && o.policies > 0) out.push(`card charged ${o.captured} times`);
  if (o.policies > e.policies) out.push(`${o.policies} policies issued`);
  if (o.policies < e.policies) out.push("no policy issued");
  if (o.certificates > e.certificates) out.push(`${o.certificates} certificates emailed`);
  if (o.certificates < e.certificates && o.policies >= e.policies) out.push("policy issued but no certificate");
  if (o.refunded !== e.refunded && o.captured <= e.captured) out.push(`expected ${e.refunded} refund(s), saw ${o.refunded}`);
  if (o.chargeCalls > e.maxChargeCalls) out.push(`a declined card was tried ${o.chargeCalls} times`);
  return out;
}

async function count(db: PGlite, sql: string): Promise<number> {
  return (await db.query<{ n: number }>(sql)).rows[0].n;
}

export function find(id: string): Scenario | undefined {
  return SCENARIOS.find((s) => s.id === id);
}

export async function runOn(db: PGlite, engine: "legacy" | "durable", s: Scenario, cfg: Config = SAFE, key = "bind-001"): Promise<Outcome> {
  await resetDb(db);
  const runner = engine === "durable" ? new Workflows(db, cfg) : new EventChain(db);
  runner.p.faults = s.faults.map((f) => ({ ...f }));
  for (let i = 0; i < s.submits; i++) {
    if (runner instanceof Workflows) await runner.start(key, SAMPLE);
    else await runner.request(SAMPLE);
  }
  await runner.drain();
  const counts = {
    captured: await count(db, "select count(*)::int as n from charges where status = 'captured'"),
    refunded: await count(db, "select count(*)::int as n from charges where status = 'refunded'"),
    policies: await count(db, "select count(*)::int as n from policies"),
    certificates: await count(db, "select count(*)::int as n from certificates"),
    chargeCalls: runner.p.chargeCalls,
  };
  const found = problems(counts, s.expect);
  const trace = (await db.query<Outcome["trace"][number]>("select at, actor, event, detail from trace order by seq")).rows;
  const workflow = runner instanceof Workflows ? await runner.get(1) : undefined;
  return { engine, ...counts, problems: found, pass: found.length === 0, trace, workflow };
}

export async function runScenario(db: PGlite, id: string) {
  const s = find(id);
  if (!s) return null;
  const { faults, ...meta } = s;
  return { scenario: meta, legacy: await runOn(db, "legacy", s), durable: await runOn(db, "durable", s) };
}
