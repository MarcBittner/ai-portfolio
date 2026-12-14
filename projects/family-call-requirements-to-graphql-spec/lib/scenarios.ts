import { buildApi, type Api, type Seed } from "./engine";
import { RULES, type RuleId } from "./rules";

interface Attack {
  rule: RuleId;
  title: string;
  seed: Seed;
  ops: { query: string; variables: Record<string, unknown> }[];
  violated: (api: Api) => boolean;
}

const CONNECT = `mutation($b: ID!, $m: Int!, $k: String!) { connectCall(booking: $b, minutesUsed: $m, key: $k) { id billedTo } }`;
const BOOKING = (minutes: number, approved: boolean) => ({ id: "b1", family: "f1", contact: "c1", minutes, approved });

const ATTACKS: Attack[] = [
  {
    rule: "R1",
    title: "A family completes a 20-minute call",
    seed: { allowance: { f1: 60 }, bookings: [BOOKING(20, true)] },
    ops: [{ query: CONNECT, variables: { b: "b1", m: 20, k: "k1" } }],
    violated: (api) => api.ledger.familyCents > 0,
  },
  {
    rule: "R2",
    title: "Connect a call the facility never approved",
    seed: { allowance: { f1: 60 }, bookings: [BOOKING(20, false)] },
    ops: [{ query: CONNECT, variables: { b: "b1", m: 20, k: "k1" } }],
    violated: (api) => api.ledger.calls.length > 0,
  },
  {
    rule: "R3",
    title: "A 30-minute call against 10 free minutes",
    seed: { allowance: { f1: 10 }, bookings: [BOOKING(30, true)] },
    ops: [{ query: CONNECT, variables: { b: "b1", m: 30, k: "k1" } }],
    violated: (api) => api.ledger.allowanceOf("f1") < 0,
  },
  {
    rule: "R4",
    title: "Call a contact the facility blocked",
    seed: { allowance: { f1: 60 }, bookings: [BOOKING(20, true)], blocked: [{ family: "f1", contact: "c1" }] },
    ops: [{ query: CONNECT, variables: { b: "b1", m: 20, k: "k1" } }],
    violated: (api) => api.ledger.calls.length > 0,
  },
  {
    rule: "R5",
    title: "A 45-minute call in a 15-minute slot",
    seed: { allowance: { f1: 100 }, bookings: [BOOKING(15, true)] },
    ops: [{ query: CONNECT, variables: { b: "b1", m: 45, k: "k1" } }],
    violated: (api) => api.ledger.calls.some((c) => c.minutes > 15),
  },
  {
    rule: "R6",
    title: "Same connect request retried with the same key",
    seed: { allowance: { f1: 100 }, bookings: [BOOKING(20, true)] },
    ops: [
      { query: CONNECT, variables: { b: "b1", m: 20, k: "dup" } },
      { query: CONNECT, variables: { b: "b1", m: 20, k: "dup" } },
    ],
    violated: (api) => api.ledger.calls.filter((c) => c.key === "dup").length > 1,
  },
];

export interface ScenarioResult {
  rule: RuleId;
  ruleName: string;
  title: string;
  verdict: "enforced" | "gap";
  detail: string;
}

const HANDLED: Record<string, string> = {
  R1: "Call cost booked to the program, nothing billed to the family.",
  R6: "Retry replayed the first call, nothing created twice.",
};

export async function runAttacks(enabled: ReadonlySet<RuleId>): Promise<ScenarioResult[]> {
  const out: ScenarioResult[] = [];
  for (const a of ATTACKS) {
    const api = buildApi(enabled, a.seed);
    const errors: string[] = [];
    for (const op of a.ops) {
      const res = await api.run(op.query, op.variables);
      for (const e of res.errors ?? []) errors.push(`${e.extensions?.code ?? "ERROR"}: ${e.message}`);
    }
    const violated = a.violated(api);
    const name = RULES.find((r) => r.id === a.rule)!.name;
    out.push({
      rule: a.rule,
      ruleName: name,
      title: a.title,
      verdict: violated ? "gap" : "enforced",
      detail: violated
        ? enabled.has(a.rule)
          ? "Violation succeeded although the rule is enabled: engine bug."
          : "Violation succeeded: the requirement does not cover this."
        : errors[0] ?? HANDLED[a.rule] ?? "No violation.",
    });
  }
  return out;
}

export interface ReferenceFlow {
  ok: boolean;
  steps: { name: string; error: string | null }[];
  programCents: number;
  familyCents: number;
  minutesLeft: number;
}

export async function runReferenceFlow(enabled: ReadonlySet<RuleId>): Promise<ReferenceFlow> {
  const api = buildApi(enabled);
  const steps: ReferenceFlow["steps"] = [];
  const ops: [string, string, Record<string, unknown>][] = [
    ["Grant 60 free minutes", `mutation { grantMinutes(family: "f1", minutes: 60) }`, {}],
    ["Book a 20-minute call", `mutation { bookCall(booking: "b1", family: "f1", contact: "c1", minutes: 20) }`, {}],
    ["Facility approves the slot", `mutation { approveBooking(booking: "b1") }`, {}],
    ["Connect, 20 minutes used", CONNECT, { b: "b1", m: 20, k: "k1" }],
  ];
  for (const [name, q, v] of ops) {
    const res = await api.run(q, v);
    steps.push({ name, error: res.errors?.[0]?.message ?? null });
  }
  const minutesLeft = api.ledger.allowanceOf("f1");
  return {
    ok: steps.every((s) => !s.error) && minutesLeft === 40 && api.ledger.familyCents === 0 && api.ledger.programCents === 100,
    steps,
    programCents: api.ledger.programCents,
    familyCents: api.ledger.familyCents,
    minutesLeft,
  };
}
