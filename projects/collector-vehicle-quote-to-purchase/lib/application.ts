import { computeQuote, validateQuoteInput, type Quote } from "./quote";
import { verifyIdToken } from "./identity";
import { appendAudit, randomId, store, type ApplicationRecord } from "./store";

export type Applicant = {
  fullName: string;
  email: string;
  phone: string;
  garagingZip: string;
  effectiveDate: string;
  lienholder: string;
};

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export type ApplicationView = {
  applicationId: string;
  status: ApplicationRecord["status"];
  createdAt: string;
  rateLockUntil: string;
  quote: Quote;
  applicant: Applicant;
  identity: { sub: string; emailVerified: boolean };
};

export function toApplicationView(a: ApplicationRecord): ApplicationView {
  return {
    applicationId: a.applicationId,
    status: a.status,
    createdAt: a.createdAt,
    rateLockUntil: a.rateLockUntil,
    quote: a.quote,
    applicant: a.applicant,
    identity: { sub: a.identity.sub, emailVerified: true },
  };
}

export function validateApplicant(raw: unknown, now: Date = new Date()): { applicant?: Applicant; errors: string[] } {
  const errors: string[] = [];
  const o = (raw ?? {}) as Record<string, unknown>;
  const str = (k: string): string => (typeof o[k] === "string" ? (o[k] as string).trim() : "");
  const fullName = str("fullName");
  const email = str("email").toLowerCase();
  const phone = str("phone");
  const garagingZip = str("garagingZip");
  const effectiveDate = str("effectiveDate");
  const lienholder = str("lienholder");
  if (fullName.length < 2) errors.push("fullName: enter the named insured's full name");
  if (!EMAIL_RE.test(email)) errors.push("email: enter a valid email address");
  const digits = phone.replace(/\D/g, "");
  if (digits.length < 10 || digits.length > 15) errors.push("phone: enter a phone number with 10-15 digits");
  if (!/^\d{5}$/.test(garagingZip)) errors.push("garagingZip: enter a 5-digit ZIP code");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(effectiveDate) || Number.isNaN(Date.parse(effectiveDate + "T00:00:00Z"))) {
    errors.push("effectiveDate: use YYYY-MM-DD");
  } else {
    const today = now.toISOString().slice(0, 10);
    if (effectiveDate < today) errors.push("effectiveDate: cannot be in the past");
  }
  if (lienholder.length > 80) errors.push("lienholder: 80 characters or fewer");
  if (errors.length) return { errors };
  return { errors: [], applicant: { fullName, email, phone, garagingZip, effectiveDate, lienholder } };
}

export type SubmitResult =
  | { ok: true; application: ApplicationView }
  | { ok: false; status: number; error: string; errors?: string[] };

export function submitApplication(raw: unknown, now: Date = new Date()): SubmitResult {
  const o = (raw ?? {}) as Record<string, unknown>;
  const q = validateQuoteInput(o.quoteInput);
  const a = validateApplicant(o.applicant, now);
  const errors = [...q.errors, ...a.errors];
  if (errors.length || !q.input || !a.applicant) return { ok: false, status: 400, error: "validation_failed", errors };

  const token = typeof o.idToken === "string" ? o.idToken : "";
  const verified = verifyIdToken(token, Math.floor(now.getTime() / 1000));
  if (!verified.ok || !verified.claims) {
    return { ok: false, status: 401, error: "identity_not_verified" };
  }
  if (verified.claims.email.toLowerCase() !== a.applicant.email) {
    return { ok: false, status: 401, error: "identity_email_mismatch" };
  }

  // The server recomputes the premium from the inputs; a price sent by the browser is never trusted.
  const quote = computeQuote(q.input);
  const applicationId = randomId("APP");
  const record: ApplicationRecord = {
    applicationId,
    createdAt: now.toISOString(),
    quote,
    applicant: a.applicant,
    identity: { sub: verified.claims.sub, email: verified.claims.email },
    status: "application-received",
    rateLockUntil: new Date(now.getTime() + 30 * 24 * 3600 * 1000).toISOString(),
  };
  store().applications.set(applicationId, record);
  appendAudit("application.submitted", `${applicationId} quote ${quote.quoteId} identity ${verified.claims.sub}`, now);
  return { ok: true, application: toApplicationView(record) };
}
