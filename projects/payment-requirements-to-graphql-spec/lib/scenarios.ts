import { buildApi, type Api, type Seed } from "./engine";
import { RULES, type RuleId } from "./rules";

interface Attack {
  rule: RuleId;
  title: string;
  seed: Seed;
  ops: { query: string; variables: Record<string, unknown> }[];
  violated: (api: Api) => boolean;
}

const DEPOSIT = `mutation($c: ID!, $a: Int!, $k: String!) { deposit(client: $c, amountCents: $a, key: $k) { id account } }`;
const SETTLE = `mutation($i: ID!, $k: String!) { settleInvoice(invoice: $i, key: $k) { id } }`;
const FEE = `mutation($c: ID!, $a: Int!, $k: String!) { chargeProcessorFee(client: $c, amountCents: $a, key: $k) { id account } }`;
const REFUND = `mutation($c: ID!, $a: Int!, $k: String!) { refund(client: $c, amountCents: $a, key: $k) { id } }`;

const ATTACKS: Attack[] = [
  {
    rule: "R1",
    title: "Client deposit of $5,000 arrives",
    seed: {},
    ops: [{ query: DEPOSIT, variables: { c: "c1", a: 500000, k: "d1" } }],
    violated: (api) => api.ledger.txns.some((t) => t.kind === "deposit" && t.account === "operating"),
  },
  {
    rule: "R2",
    title: "Settle an invoice nobody approved",
    seed: { trust: { c1: 500000 }, invoices: [{ id: "i1", client: "c1", amountCents: 300000, approved: false }] },
    ops: [{ query: SETTLE, variables: { i: "i1", k: "s1" } }],
    violated: (api) => api.ledger.operating > 0,
  },
  {
    rule: "R3",
    title: "Settle $3,000 against a $1,000 trust balance",
    seed: { trust: { c1: 100000 }, invoices: [{ id: "i1", client: "c1", amountCents: 300000, approved: true }] },
    ops: [{ query: SETTLE, variables: { i: "i1", k: "s1" } }],
    violated: (api) => api.ledger.trustOf("c1") < 0,
  },
  {
    rule: "R4",
    title: "Card fee of $150 charged for a client's payment",
    seed: { trust: { c1: 500000 }, operating: 100000 },
    ops: [{ query: FEE, variables: { c: "c1", a: 15000, k: "f1" } }],
    violated: (api) => api.ledger.trustOf("c1") < 500000,
  },
  {
    rule: "R5",
    title: "Refund $3,000 when $1,000 is unearned",
    seed: { trust: { c1: 100000 }, operating: 1000000 },
    ops: [{ query: REFUND, variables: { c: "c1", a: 300000, k: "r1" } }],
    violated: (api) => api.ledger.txns.some((t) => t.kind === "refund" && t.amountCents > 100000),
  },
  {
    rule: "R6",
    title: "Same deposit request retried with the same key",
    seed: {},
    ops: [
      { query: DEPOSIT, variables: { c: "c1", a: 100000, k: "dup" } },
      { query: DEPOSIT, variables: { c: "c1", a: 100000, k: "dup" } },
    ],
    violated: (api) => api.ledger.txns.filter((t) => t.kind === "deposit" && t.key === "dup").length > 1,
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
  R1: "Deposit routed to the trust account.",
  R4: "Fee debited from the operating account.",
  R6: "Retry replayed the first transaction, nothing posted twice.",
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
  operatingCents: number;
  trustCents: number;
}

export async function runReferenceFlow(enabled: ReadonlySet<RuleId>): Promise<ReferenceFlow> {
  const api = buildApi(enabled);
  const steps: ReferenceFlow["steps"] = [];
  const ops: [string, string, Record<string, unknown>][] = [
    ["Deposit $5,000", DEPOSIT, { c: "c1", a: 500000, k: "d1" }],
    ["Issue invoice $3,000", `mutation { issueInvoice(invoice: "i1", client: "c1", amountCents: 300000) }`, {}],
    ["Approve invoice", `mutation { approveInvoice(invoice: "i1") }`, {}],
    ["Settle invoice", SETTLE, { i: "i1", k: "s1" }],
    ["Card fee $150", FEE, { c: "c1", a: 15000, k: "f1" }],
    ["Refund $2,000 unearned", REFUND, { c: "c1", a: 200000, k: "r1" }],
  ];
  for (const [name, q, v] of ops) {
    const res = await api.run(q, v);
    steps.push({ name, error: res.errors?.[0]?.message ?? null });
  }
  const trustCents = api.ledger.trustOf("c1");
  return {
    ok: steps.every((s) => !s.error) && trustCents === 0 && api.ledger.operating === 285000,
    steps,
    operatingCents: api.ledger.operating,
    trustCents,
  };
}
