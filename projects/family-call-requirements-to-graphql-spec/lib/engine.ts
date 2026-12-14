import { GraphQLError, buildSchema, graphql, type GraphQLSchema } from "graphql";
import { RULES, type RuleId } from "./rules";

export const COST_CENTS_PER_MINUTE = 5;

export interface Call {
  id: string;
  family: string;
  contact: string;
  minutes: number;
  billedTo: "program" | "family";
  key: string | null;
}

interface Booking {
  id: string;
  family: string;
  contact: string;
  minutes: number;
  approved: boolean;
}

export interface Seed {
  allowance?: Record<string, number>;
  bookings?: Booking[];
  blocked?: { family: string; contact: string }[];
}

export class Ledger {
  allowance = new Map<string, number>();
  bookings = new Map<string, Booking>();
  blocked = new Set<string>();
  calls: Call[] = [];
  byKey = new Map<string, Call>();
  programCents = 0;
  familyCents = 0;
  private n = 0;

  seed(s: Seed) {
    for (const [f, v] of Object.entries(s.allowance ?? {})) this.allowance.set(f, v);
    for (const b of s.bookings ?? []) this.bookings.set(b.id, { ...b });
    for (const b of s.blocked ?? []) this.blocked.add(`${b.family}:${b.contact}`);
  }

  allowanceOf(family: string) {
    return this.allowance.get(family) ?? 0;
  }

  record(c: Omit<Call, "id">): Call {
    const call = { ...c, id: `call${++this.n}` };
    this.calls.push(call);
    if (call.key) this.byKey.set(call.key, call);
    return call;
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
type Call { id: ID! family: ID! contact: ID! minutes: Int! billedTo: String! }
type FamilyBalance { family: ID! minutes: Int! }
type Balances { programCents: Int! familyCents: Int! allowances: [FamilyBalance!]! }
type Query { balances: Balances! calls: [Call!]! }
type Mutation {
  grantMinutes(family: ID!, minutes: Int!): Boolean!
  blockContact(family: ID!, contact: ID!): Boolean!
  bookCall(booking: ID!, family: ID!, contact: ID!, minutes: Int!): Boolean!
  approveBooking(booking: ID!): Boolean!
  connectCall(booking: ID!, minutesUsed: Int!, key: ${key}): Call!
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

  const positive = (n: number) => {
    if (!Number.isInteger(n) || n <= 0) fail("BAD_MINUTES", "minutes must be a positive integer");
  };

  const rootValue = {
    balances: () => ({
      programCents: ledger.programCents,
      familyCents: ledger.familyCents,
      allowances: [...ledger.allowance].map(([family, minutes]) => ({ family, minutes })),
    }),
    calls: () => ledger.calls,
    grantMinutes: ({ family, minutes }: { family: string; minutes: number }) => {
      positive(minutes);
      ledger.allowance.set(family, ledger.allowanceOf(family) + minutes);
      return true;
    },
    blockContact: ({ family, contact }: { family: string; contact: string }) => {
      ledger.blocked.add(`${family}:${contact}`);
      return true;
    },
    bookCall: ({ booking, family, contact, minutes }: { booking: string; family: string; contact: string; minutes: number }) => {
      positive(minutes);
      ledger.bookings.set(booking, { id: booking, family, contact, minutes, approved: false });
      return true;
    },
    approveBooking: ({ booking }: { booking: string }) => {
      const b = ledger.bookings.get(booking) ?? fail("NO_SUCH_BOOKING", `booking ${booking} not found`);
      b.approved = true;
      return true;
    },
    connectCall: ({ booking, minutesUsed, key }: { booking: string; minutesUsed: number; key?: string }) => {
      if (on("R6") && key) {
        const prior = ledger.byKey.get(key);
        if (prior) return prior;
      }
      positive(minutesUsed);
      const b = ledger.bookings.get(booking) ?? fail("NO_SUCH_BOOKING", `booking ${booking} not found`);
      if (on("R2") && !b.approved) fail("BOOKING_NOT_APPROVED", "the facility has not approved this slot");
      if (on("R4") && ledger.blocked.has(`${b.family}:${b.contact}`)) fail("CONTACT_BLOCKED", "this contact is blocked for the resident's family");
      if (on("R5") && minutesUsed > b.minutes) fail("OVER_SLOT_LENGTH", "the call would run longer than the booked slot");
      if (on("R3") && ledger.allowanceOf(b.family) < minutesUsed) fail("ALLOWANCE_EXCEEDED", "the call would take the free-minute balance below zero");
      ledger.allowance.set(b.family, ledger.allowanceOf(b.family) - minutesUsed);
      const billedTo = on("R1") ? "program" : "family";
      const cost = minutesUsed * COST_CENTS_PER_MINUTE;
      if (billedTo === "program") ledger.programCents += cost;
      else ledger.familyCents += cost;
      return ledger.record({ family: b.family, contact: b.contact, minutes: minutesUsed, billedTo, key: key ?? null });
    },
  };

  return {
    schema,
    ledger,
    run: (query, variableValues) => graphql({ schema, source: query, rootValue, variableValues }),
  };
}
