import { GraphQLError, buildSchema, graphql, type GraphQLSchema } from "graphql";
import { RULES, type RuleId } from "./rules";

export interface Txn {
  id: string;
  kind: "deposit" | "settle" | "fee" | "refund";
  client: string;
  amountCents: number;
  account: "trust" | "operating";
  key: string | null;
}

interface Invoice {
  id: string;
  client: string;
  amountCents: number;
  approved: boolean;
}

export interface Seed {
  trust?: Record<string, number>;
  operating?: number;
  invoices?: Invoice[];
}

export class Ledger {
  trust = new Map<string, number>();
  operating = 0;
  invoices = new Map<string, Invoice>();
  txns: Txn[] = [];
  byKey = new Map<string, Txn>();
  private n = 0;

  seed(s: Seed) {
    for (const [c, v] of Object.entries(s.trust ?? {})) this.trust.set(c, v);
    this.operating = s.operating ?? 0;
    for (const i of s.invoices ?? []) this.invoices.set(i.id, { ...i });
  }

  trustOf(client: string) {
    return this.trust.get(client) ?? 0;
  }

  post(t: Omit<Txn, "id">): Txn {
    const txn = { ...t, id: `tx${++this.n}` };
    this.txns.push(txn);
    if (txn.key) this.byKey.set(`${txn.kind}:${txn.key}`, txn);
    return txn;
  }
}

function fail(code: string, message: string): never {
  throw new GraphQLError(message, { extensions: { code } });
}

export function buildSdl(enabled: ReadonlySet<RuleId>): string {
  const doc = RULES.filter((r) => enabled.has(r.id))
    .map((r) => `# ${r.id} ${r.name}: ${r.statement}`)
    .join("\n");
  const key = enabled.has("R6") ? "String!" : "String";
  return `${doc || "# no rules enabled"}
type Txn { id: ID! kind: String! client: ID! amountCents: Int! account: String! }
type ClientBalance { client: ID! trustCents: Int! }
type Balances { operatingCents: Int! trustByClient: [ClientBalance!]! }
type Query { balances: Balances! transactions: [Txn!]! }
type Mutation {
  deposit(client: ID!, amountCents: Int!, key: ${key}): Txn!
  issueInvoice(invoice: ID!, client: ID!, amountCents: Int!): Boolean!
  approveInvoice(invoice: ID!): Boolean!
  settleInvoice(invoice: ID!, key: ${key}): Txn!
  chargeProcessorFee(client: ID!, amountCents: Int!, key: ${key}): Txn!
  refund(client: ID!, amountCents: Int!, key: ${key}): Txn!
}
`;
}

export interface Api {
  schema: GraphQLSchema;
  ledger: Ledger;
  run: (query: string, variables?: Record<string, unknown>) => ReturnType<typeof graphql>;
}

export function buildApi(enabled: ReadonlySet<RuleId>, seed?: Seed): Api {
  const ledger = new Ledger();
  if (seed) ledger.seed(seed);
  const schema = buildSchema(buildSdl(enabled));
  const on = (id: RuleId) => enabled.has(id);

  const replay = (kind: Txn["kind"], key: string | null | undefined) =>
    on("R6") && key ? ledger.byKey.get(`${kind}:${key}`) : undefined;

  const positive = (n: number) => {
    if (!Number.isInteger(n) || n <= 0) fail("BAD_AMOUNT", "amountCents must be a positive integer");
  };

  const rootValue = {
    balances: () => ({
      operatingCents: ledger.operating,
      trustByClient: [...ledger.trust].map(([client, trustCents]) => ({ client, trustCents })),
    }),
    transactions: () => ledger.txns,
    deposit: ({ client, amountCents, key }: { client: string; amountCents: number; key?: string }) => {
      const prior = replay("deposit", key);
      if (prior) return prior;
      positive(amountCents);
      const account = on("R1") ? "trust" : "operating";
      if (account === "trust") ledger.trust.set(client, ledger.trustOf(client) + amountCents);
      else ledger.operating += amountCents;
      return ledger.post({ kind: "deposit", client, amountCents, account, key: key ?? null });
    },
    issueInvoice: ({ invoice, client, amountCents }: { invoice: string; client: string; amountCents: number }) => {
      positive(amountCents);
      ledger.invoices.set(invoice, { id: invoice, client, amountCents, approved: false });
      return true;
    },
    approveInvoice: ({ invoice }: { invoice: string }) => {
      const inv = ledger.invoices.get(invoice) ?? fail("NO_SUCH_INVOICE", `invoice ${invoice} not found`);
      inv.approved = true;
      return true;
    },
    settleInvoice: ({ invoice, key }: { invoice: string; key?: string }) => {
      const prior = replay("settle", key);
      if (prior) return prior;
      const inv = ledger.invoices.get(invoice) ?? fail("NO_SUCH_INVOICE", `invoice ${invoice} not found`);
      if (on("R2") && !inv.approved) fail("INVOICE_NOT_APPROVED", "funds cannot leave trust before the invoice is approved");
      if (on("R3") && ledger.trustOf(inv.client) < inv.amountCents)
        fail("TRUST_BALANCE_INSUFFICIENT", "settlement would take the client trust balance below zero");
      ledger.trust.set(inv.client, ledger.trustOf(inv.client) - inv.amountCents);
      ledger.operating += inv.amountCents;
      return ledger.post({ kind: "settle", client: inv.client, amountCents: inv.amountCents, account: "operating", key: key ?? null });
    },
    chargeProcessorFee: ({ client, amountCents, key }: { client: string; amountCents: number; key?: string }) => {
      const prior = replay("fee", key);
      if (prior) return prior;
      positive(amountCents);
      const account = on("R4") ? "operating" : "trust";
      if (account === "operating") ledger.operating -= amountCents;
      else ledger.trust.set(client, ledger.trustOf(client) - amountCents);
      return ledger.post({ kind: "fee", client, amountCents, account, key: key ?? null });
    },
    refund: ({ client, amountCents, key }: { client: string; amountCents: number; key?: string }) => {
      const prior = replay("refund", key);
      if (prior) return prior;
      positive(amountCents);
      if (on("R5") && amountCents > ledger.trustOf(client))
        fail("REFUND_EXCEEDS_UNEARNED", "refund exceeds the client's unearned trust balance");
      ledger.trust.set(client, ledger.trustOf(client) - amountCents);
      return ledger.post({ kind: "refund", client, amountCents, account: "trust", key: key ?? null });
    },
  };

  return {
    schema,
    ledger,
    run: (query, variableValues) => graphql({ schema, source: query, rootValue, variableValues }),
  };
}
