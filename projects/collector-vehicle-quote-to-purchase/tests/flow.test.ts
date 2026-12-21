import { simulateOidcFlow } from "@/lib/identity";
import { submitApplication } from "@/lib/application";
import { issueChallenge, bindPolicy, listPolicies, getPolicy, paymentSchedule, addMonths, maskEmail } from "@/lib/purchase";
import { store, verifyAuditChain } from "@/lib/store";
import { GUIDED_QUOTE_INPUT, APPLICANT_PRESET } from "@/lib/cases";

const NOW = new Date("2026-12-20T12:00:00Z");
const APPLICANT = { ...APPLICANT_PRESET, effectiveDate: "2027-01-15" };

function token(nowSec = Math.floor(NOW.getTime() / 1000)): string {
  const flow = simulateOidcFlow(APPLICANT.email, APPLICANT.fullName, nowSec);
  if (!flow.ok) throw new Error("flow failed");
  return flow.idToken;
}

describe("application submission", () => {
  it("rejects an application without a verified ID token", () => {
    const out = submitApplication({ quoteInput: GUIDED_QUOTE_INPUT, applicant: APPLICANT, idToken: "nope" }, NOW);
    expect(out.ok).toBe(false);
    if (!out.ok) expect(out.status).toBe(401);
  });

  it("rejects an ID token whose email does not match the applicant", () => {
    const other = simulateOidcFlow("someone.else@example.com", "Someone Else", Math.floor(NOW.getTime() / 1000));
    if (!other.ok) throw new Error("flow failed");
    const out = submitApplication({ quoteInput: GUIDED_QUOTE_INPUT, applicant: APPLICANT, idToken: other.idToken }, NOW);
    expect(out.ok).toBe(false);
    if (!out.ok) expect(out.error).toBe("identity_email_mismatch");
  });

  it("rejects a past effective date and bad fields", () => {
    const out = submitApplication({ quoteInput: { ...GUIDED_QUOTE_INPUT, agreedValue: 1 }, applicant: { ...APPLICANT, garagingZip: "abc", effectiveDate: "2020-01-01" }, idToken: token() }, NOW);
    expect(out.ok).toBe(false);
    if (!out.ok) {
      expect(out.status).toBe(400);
      expect(out.errors?.join(" ")).toContain("effectiveDate");
      expect(out.errors?.join(" ")).toContain("garagingZip");
      expect(out.errors?.join(" ")).toContain("agreedValue");
    }
  });

  it("recomputes the premium on the server and stores the application", () => {
    const out = submitApplication({ quoteInput: { ...GUIDED_QUOTE_INPUT, annualMiles: 8000 }, applicant: APPLICANT, idToken: token() }, NOW);
    expect(out.ok).toBe(true);
    if (!out.ok) return;
    expect(out.application.applicationId).toMatch(/^APP-[0-9A-F]{6}$/);
    expect(out.application.quote.annualPremium).toBe(938.02);
    expect(out.application.quote.totalDue).toBe(963.02);
    const expected = submitApplication({ quoteInput: GUIDED_QUOTE_INPUT, applicant: APPLICANT, idToken: token() }, NOW);
    expect(expected.ok).toBe(true);
    if (expected.ok) {
      expect(expected.application.quote.annualPremium).toBe(646.91);
      expect(expected.application.rateLockUntil).toBe("2027-01-19T12:00:00.000Z");
    }
  });
});

describe("purchase and bind", () => {
  let applicationId = "";
  beforeAll(() => {
    const out = submitApplication({ quoteInput: GUIDED_QUOTE_INPUT, applicant: APPLICANT, idToken: token() }, NOW);
    if (!out.ok) throw new Error("could not create application");
    applicationId = out.application.applicationId;
  });

  it("requires a matching CSRF challenge, consent, matching signature and a valid plan", () => {
    const noCsrf = bindPolicy({ applicationId, csrfToken: "bogus", idempotencyKey: "idem-abcdefgh", signatureName: APPLICANT.fullName, plan: "pay-in-full", consent: true }, NOW);
    expect(noCsrf.ok).toBe(false);
    if (!noCsrf.ok) expect(noCsrf.status).toBe(403);

    const ch = issueChallenge({ applicationId }, NOW);
    if (!ch.ok) throw new Error("no challenge");
    const wrongApp = bindPolicy({ applicationId, csrfToken: ch.csrfToken, idempotencyKey: "idem-abcdefgh", signatureName: APPLICANT.fullName, plan: "pay-in-full", consent: true }, new Date(NOW.getTime() + 16 * 60 * 1000));
    expect(wrongApp.ok).toBe(false);
    if (!wrongApp.ok) expect(wrongApp.error).toBe("csrf_expired");

    const noConsent = bindPolicy({ applicationId, csrfToken: ch.csrfToken, idempotencyKey: "idem-abcdefgh", signatureName: APPLICANT.fullName, plan: "pay-in-full", consent: false }, NOW);
    expect(noConsent.ok).toBe(false);
    if (!noConsent.ok) expect(noConsent.error).toBe("consent_required");

    const badSig = bindPolicy({ applicationId, csrfToken: ch.csrfToken, idempotencyKey: "idem-abcdefgh", signatureName: "Someone Else", plan: "pay-in-full", consent: true }, NOW);
    expect(badSig.ok).toBe(false);
    if (!badSig.ok) expect(badSig.error).toBe("signature_mismatch");

    const badPlan = bindPolicy({ applicationId, csrfToken: ch.csrfToken, idempotencyKey: "idem-abcdefgh", signatureName: APPLICANT.fullName, plan: "monthly-12", consent: true }, NOW);
    expect(badPlan.ok).toBe(false);
    if (!badPlan.ok) expect(badPlan.error).toBe("invalid_plan");

    const noKey = bindPolicy({ applicationId, csrfToken: ch.csrfToken, idempotencyKey: "x", signatureName: APPLICANT.fullName, plan: "pay-in-full", consent: true }, NOW);
    expect(noKey.ok).toBe(false);
    if (!noKey.ok) expect(noKey.error).toBe("idempotency_key_required");
  });

  it("binds once, replays on the same idempotency key, and writes the audit chain", () => {
    const ch = issueChallenge({ applicationId }, NOW);
    if (!ch.ok) throw new Error("no challenge");
    const body = { applicationId, csrfToken: ch.csrfToken, idempotencyKey: "idem-bind-0001", signatureName: APPLICANT.fullName, plan: "monthly-6", consent: true };
    const first = bindPolicy(body, NOW);
    expect(first.ok).toBe(true);
    if (!first.ok) return;
    expect(first.replayed).toBe(false);
    expect(first.policy.policyNumber).toMatch(/^POL-\d{5}$/);
    expect(first.policy.status).toBe("bound");
    expect(first.policy.maskedEmail).toBe("j***@example.com");
    expect(first.policy.payments).toHaveLength(6);
    const sum = first.policy.payments.reduce((a, p) => a + Math.round(p.amount * 100), 0);
    expect(sum).toBe(Math.round(671.91 * 100));
    expect(first.policy.audit.some((e) => e.event === "policy.bound")).toBe(true);
    expect(verifyAuditChain(store().audit)).toBe(true);

    const replay = bindPolicy({ ...body, csrfToken: "used-up" }, NOW);
    expect(replay.ok).toBe(true);
    if (replay.ok) {
      expect(replay.replayed).toBe(true);
      expect(replay.policy.policyNumber).toBe(first.policy.policyNumber);
    }

    const after = issueChallenge({ applicationId }, NOW);
    expect(after.ok).toBe(false);
    if (!after.ok) expect(after.status).toBe(409);
    expect(getPolicy(first.policy.policyNumber)?.policyNumber).toBe(first.policy.policyNumber);
    expect(listPolicies().length).toBeGreaterThanOrEqual(1);
  });

  it("builds payment schedules and month ends correctly", () => {
    expect(addMonths("2027-01-31", 1)).toBe("2027-02-28");
    expect(addMonths("2027-01-15", 5)).toBe("2027-06-15");
    expect(paymentSchedule(671.91, "pay-in-full", "2027-01-15")).toEqual([{ number: 1, dueDate: "2027-01-15", amount: 671.91 }]);
    const six = paymentSchedule(671.91, "monthly-6", "2027-01-15");
    expect(six).toHaveLength(6);
    expect(six[0]).toEqual({ number: 1, dueDate: "2027-01-15", amount: 112.01 });
    expect(six[1]).toEqual({ number: 2, dueDate: "2027-02-15", amount: 111.98 });
    expect(maskEmail("jordan.avery@example.com")).toBe("j***@example.com");
  });
});
