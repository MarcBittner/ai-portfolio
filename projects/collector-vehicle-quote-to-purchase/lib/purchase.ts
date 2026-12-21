import { createHash, randomBytes } from "node:crypto";
import { appendAudit, store, type Payment, type PolicyRecord } from "./store";

export const PLANS = ["pay-in-full", "monthly-6"] as const;
export type Plan = (typeof PLANS)[number];
export const PLAN_LABELS: Record<Plan, string> = {
  "pay-in-full": "Pay in full",
  "monthly-6": "6 monthly payments",
};

const CHALLENGE_TTL_MS = 15 * 60 * 1000;

export function maskEmail(email: string): string {
  const [local, domain] = email.split("@");
  if (!domain) return "***";
  return `${local.slice(0, 1)}***@${domain}`;
}

export function addMonths(ymd: string, months: number): string {
  const [y, m, d] = ymd.split("-").map(Number);
  const total = m - 1 + months;
  const ny = y + Math.floor(total / 12);
  const nm = ((total % 12) + 12) % 12;
  const lastDay = new Date(Date.UTC(ny, nm + 1, 0)).getUTCDate();
  const nd = Math.min(d, lastDay);
  return `${ny}-${String(nm + 1).padStart(2, "0")}-${String(nd).padStart(2, "0")}`;
}

export function paymentSchedule(totalDue: number, plan: Plan, effectiveDate: string): Payment[] {
  const totalCents = Math.round(totalDue * 100);
  if (plan === "pay-in-full") return [{ number: 1, dueDate: effectiveDate, amount: totalCents / 100 }];
  const base = Math.floor(totalCents / 6);
  const remainder = totalCents - base * 6;
  return Array.from({ length: 6 }, (_, i) => ({
    number: i + 1,
    dueDate: addMonths(effectiveDate, i),
    amount: (i === 0 ? base + remainder : base) / 100,
  }));
}

export type ChallengeResult = { ok: true; csrfToken: string; expiresAt: string } | { ok: false; status: number; error: string };

export function issueChallenge(raw: unknown, now: Date = new Date()): ChallengeResult {
  const o = (raw ?? {}) as Record<string, unknown>;
  const applicationId = typeof o.applicationId === "string" ? o.applicationId : "";
  const app = store().applications.get(applicationId);
  if (!app) return { ok: false, status: 404, error: "unknown_application" };
  if (app.status === "bound") return { ok: false, status: 409, error: "already_bound" };
  const csrfToken = randomBytes(24).toString("base64url");
  const expiresAt = now.getTime() + CHALLENGE_TTL_MS;
  store().challenges.set(csrfToken, { applicationId, expiresAt });
  return { ok: true, csrfToken, expiresAt: new Date(expiresAt).toISOString() };
}

export type BindResult =
  | { ok: true; policy: PolicyRecord; replayed: boolean }
  | { ok: false; status: number; error: string };

function newPolicyNumber(): string {
  const s = store();
  for (let i = 0; i < 20; i++) {
    const n = `POL-${String(10000 + (randomBytes(2).readUInt16BE(0) % 90000))}`;
    if (!s.policies.has(n)) return n;
  }
  throw new Error("could not allocate a policy number");
}

export function bindPolicy(raw: unknown, now: Date = new Date()): BindResult {
  const o = (raw ?? {}) as Record<string, unknown>;
  const s = store();
  const applicationId = typeof o.applicationId === "string" ? o.applicationId : "";
  const app = s.applications.get(applicationId);
  if (!app) return { ok: false, status: 404, error: "unknown_application" };

  const idempotencyKey = typeof o.idempotencyKey === "string" ? o.idempotencyKey.trim() : "";
  if (idempotencyKey.length < 8) return { ok: false, status: 400, error: "idempotency_key_required" };
  const scopedKey = `${applicationId}:${idempotencyKey}`;
  const existing = s.idempotency.get(scopedKey);
  if (existing) {
    const policy = s.policies.get(existing);
    if (policy) return { ok: true, policy, replayed: true };
  }

  const csrfToken = typeof o.csrfToken === "string" ? o.csrfToken : "";
  const challenge = s.challenges.get(csrfToken);
  if (!challenge || challenge.applicationId !== applicationId) return { ok: false, status: 403, error: "csrf_invalid" };
  if (challenge.expiresAt < now.getTime()) return { ok: false, status: 403, error: "csrf_expired" };

  if (app.status === "bound") return { ok: false, status: 409, error: "already_bound" };
  if (o.consent !== true) return { ok: false, status: 400, error: "consent_required" };
  const signatureName = typeof o.signatureName === "string" ? o.signatureName.trim() : "";
  if (signatureName.toLowerCase() !== app.applicant.fullName.toLowerCase()) return { ok: false, status: 400, error: "signature_mismatch" };
  const plan = o.plan as Plan;
  if (!PLANS.includes(plan)) return { ok: false, status: 400, error: "invalid_plan" };

  const policyNumber = newPolicyNumber();
  const policy: PolicyRecord = {
    policyNumber,
    applicationId,
    boundAt: now.toISOString(),
    effectiveDate: app.applicant.effectiveDate,
    insuredName: app.applicant.fullName,
    maskedEmail: maskEmail(app.applicant.email),
    emailHash: createHash("sha256").update(app.applicant.email).digest("hex").slice(0, 12),
    vehicle: app.quote.vehicleLabel,
    agreedValue: app.quote.agreedValue,
    annualPremium: app.quote.annualPremium,
    policyFee: app.quote.policyFee,
    totalDue: app.quote.totalDue,
    plan,
    status: "bound",
    payments: paymentSchedule(app.quote.totalDue, plan, app.applicant.effectiveDate),
    audit: [],
  };
  s.policies.set(policyNumber, policy);
  s.idempotency.set(scopedKey, policyNumber);
  app.status = "bound";
  app.policyNumber = policyNumber;
  s.challenges.delete(csrfToken);
  appendAudit("policy.bound", `${policyNumber} application ${applicationId} plan ${plan} total ${app.quote.totalDue.toFixed(2)} USD`, now);
  return { ok: true, policy, replayed: false };
}

export function listPolicies(): PolicyRecord[] {
  return Array.from(store().policies.values()).sort((a, b) => (a.boundAt < b.boundAt ? 1 : -1));
}

export function getPolicy(policyNumber: string): PolicyRecord | null {
  return store().policies.get(policyNumber) ?? null;
}
