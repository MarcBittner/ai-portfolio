import { runGraphQL } from "@/lib/graphql";
import { simulateOidcFlow } from "@/lib/identity";
import { submitApplication } from "@/lib/application";
import { issueChallenge, bindPolicy } from "@/lib/purchase";
import { GUIDED_QUOTE_INPUT, APPLICANT_PRESET } from "@/lib/cases";

const NOW = new Date("2026-12-20T12:00:00Z");

describe("GraphQL API", () => {
  it("lists vehicles and computes a quote through the same engine as REST", async () => {
    const vehicles = await runGraphQL("{ vehicles { id label vehicleClass } }");
    expect(vehicles.errors).toBeUndefined();
    const list = (vehicles.data as { vehicles: { id: string }[] }).vehicles;
    expect(list.map((v) => v.id)).toContain("1994-porsche-911");

    const quote = await runGraphQL(
      `query Q($input: QuoteInput!) { quote(input: $input) { quoteId vehicle annualPremium policyFee totalDue steps { rule multiplier amount } } }`,
      { input: GUIDED_QUOTE_INPUT },
    );
    expect(quote.errors).toBeUndefined();
    const q = (quote.data as { quote: { annualPremium: number; totalDue: number; vehicle: string } }).quote;
    expect(q.annualPremium).toBe(646.91);
    expect(q.totalDue).toBe(671.91);
    expect(q.vehicle).toBe("1994 Porsche 911 Carrera");
  });

  it("reports invalid quote input as a GraphQL error", async () => {
    const out = await runGraphQL(`query { quote(input: { vehicleId: "nope", agreedValue: 5, annualMiles: 1, garaged: true, driverAge: 40, yearsLicensed: 20, cleanRecord: true, priorInsurance: true, liability: "50/100", deductible: 500 }) { totalDue } }`);
    expect(out.errors?.length).toBeGreaterThan(0);
  });

  it("reads a bound policy and returns null for an unknown one", async () => {
    const flow = simulateOidcFlow(APPLICANT_PRESET.email, APPLICANT_PRESET.fullName, Math.floor(NOW.getTime() / 1000));
    if (!flow.ok) throw new Error("flow failed");
    const app = submitApplication({ quoteInput: GUIDED_QUOTE_INPUT, applicant: { ...APPLICANT_PRESET, effectiveDate: "2027-01-15" }, idToken: flow.idToken }, NOW);
    if (!app.ok) throw new Error("app failed");
    const ch = issueChallenge({ applicationId: app.application.applicationId }, NOW);
    if (!ch.ok) throw new Error("challenge failed");
    const bound = bindPolicy({ applicationId: app.application.applicationId, csrfToken: ch.csrfToken, idempotencyKey: "idem-graphql-01", signatureName: APPLICANT_PRESET.fullName, plan: "pay-in-full", consent: true }, NOW);
    if (!bound.ok) throw new Error("bind failed");

    const out = await runGraphQL(
      `query P($n: ID!) { policy(policyNumber: $n) { policyNumber vehicle totalDue plan planLabel maskedEmail payments { number dueDate amount } } }`,
      { n: bound.policy.policyNumber },
    );
    expect(out.errors).toBeUndefined();
    const p = (out.data as { policy: { policyNumber: string; planLabel: string; totalDue: number } }).policy;
    expect(p.policyNumber).toBe(bound.policy.policyNumber);
    expect(p.planLabel).toBe("Pay in full");
    expect(p.totalDue).toBe(671.91);

    const missing = await runGraphQL(`{ policy(policyNumber: "POL-00000") { policyNumber } }`);
    expect((missing.data as { policy: null }).policy).toBeNull();
  });
});
