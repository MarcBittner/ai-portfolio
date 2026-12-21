import { buildSchema, graphql, GraphQLError } from "graphql";
import { computeQuote, validateQuoteInput } from "./quote";
import { VEHICLES } from "./vehicles";
import { getPolicy, listPolicies, PLAN_LABELS } from "./purchase";
import type { PolicyRecord } from "./store";

const SDL = `
  type Vehicle { id: ID!, label: String!, vehicleClass: String! }
  type PremiumStep { rule: String!, label: String!, multiplier: Float!, amount: Float! }
  type Quote {
    quoteId: ID!
    vehicle: String!
    agreedValue: Float!
    annualPremium: Float!
    policyFee: Float!
    totalDue: Float!
    currency: String!
    steps: [PremiumStep!]!
  }
  type Payment { number: Int!, dueDate: String!, amount: Float! }
  type AuditEvent { seq: Int!, at: String!, event: String!, detail: String!, hash: String! }
  type Policy {
    policyNumber: ID!
    applicationId: ID!
    insuredName: String!
    maskedEmail: String!
    vehicle: String!
    agreedValue: Float!
    annualPremium: Float!
    policyFee: Float!
    totalDue: Float!
    plan: String!
    planLabel: String!
    status: String!
    effectiveDate: String!
    boundAt: String!
    payments: [Payment!]!
    audit: [AuditEvent!]!
  }
  input QuoteInput {
    vehicleId: ID!
    agreedValue: Float!
    annualMiles: Int!
    garaged: Boolean!
    driverAge: Int!
    yearsLicensed: Int!
    cleanRecord: Boolean!
    priorInsurance: Boolean!
    liability: String!
    deductible: Int!
  }
  type Query {
    vehicles: [Vehicle!]!
    quote(input: QuoteInput!): Quote!
    policies: [Policy!]!
    policy(policyNumber: ID!): Policy
  }
`;

export const schema = buildSchema(SDL);

function policyView(p: PolicyRecord) {
  return { ...p, planLabel: PLAN_LABELS[p.plan] };
}

const rootValue = {
  vehicles: () => VEHICLES.map((v) => ({ id: v.id, label: v.label, vehicleClass: v.vehicleClass })),
  quote: ({ input }: { input: unknown }) => {
    const checked = validateQuoteInput(input);
    if (!checked.input) throw new GraphQLError(checked.errors.join("; "));
    const q = computeQuote(checked.input);
    return { ...q, vehicle: q.vehicleLabel };
  },
  policies: () => listPolicies().map(policyView),
  policy: ({ policyNumber }: { policyNumber: string }) => {
    const p = getPolicy(policyNumber);
    return p ? policyView(p) : null;
  },
};

export async function runGraphQL(source: string, variables?: Record<string, unknown>) {
  const out = await graphql({ schema, source, rootValue, variableValues: variables });
  return {
    data: out.data ?? null,
    errors: out.errors ? out.errors.map((e) => e.message) : undefined,
  };
}
