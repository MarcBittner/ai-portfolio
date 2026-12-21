import { createHash, randomBytes } from "node:crypto";
import type { Quote } from "./quote";

export type ApplicationRecord = {
  applicationId: string;
  createdAt: string;
  quote: Quote;
  applicant: { fullName: string; email: string; phone: string; garagingZip: string; effectiveDate: string; lienholder: string };
  identity: { sub: string; email: string };
  status: "application-received" | "bound";
  policyNumber?: string;
  rateLockUntil: string;
};

export type Payment = { number: number; dueDate: string; amount: number };

export type PolicyRecord = {
  policyNumber: string;
  applicationId: string;
  boundAt: string;
  effectiveDate: string;
  insuredName: string;
  maskedEmail: string;
  emailHash: string;
  vehicle: string;
  agreedValue: number;
  annualPremium: number;
  policyFee: number;
  totalDue: number;
  plan: "pay-in-full" | "monthly-6";
  status: "bound";
  payments: Payment[];
  audit: AuditEvent[];
};

export type AuditEvent = {
  seq: number;
  at: string;
  event: string;
  detail: string;
  prevHash: string;
  hash: string;
};

type Store = {
  applications: Map<string, ApplicationRecord>;
  policies: Map<string, PolicyRecord>;
  challenges: Map<string, { applicationId: string; expiresAt: number }>;
  idempotency: Map<string, string>;
  audit: AuditEvent[];
};

// One store per server process, shared across route bundles.
const g = globalThis as unknown as { __collectorQuoteDesk?: Store };

export function store(): Store {
  if (!g.__collectorQuoteDesk) {
    g.__collectorQuoteDesk = {
      applications: new Map(),
      policies: new Map(),
      challenges: new Map(),
      idempotency: new Map(),
      audit: [],
    };
  }
  return g.__collectorQuoteDesk;
}

export function appendAudit(event: string, detail: string, at: Date = new Date()): AuditEvent {
  const s = store();
  const prevHash = s.audit.length ? s.audit[s.audit.length - 1].hash : "genesis";
  const seq = s.audit.length + 1;
  const hash = createHash("sha256").update(`${seq}|${at.toISOString()}|${event}|${detail}|${prevHash}`).digest("hex");
  const entry: AuditEvent = { seq, at: at.toISOString(), event, detail, prevHash, hash };
  s.audit.push(entry);
  if (event.startsWith("policy.")) {
    const policyNumber = detail.split(" ")[0];
    const p = s.policies.get(policyNumber);
    if (p) p.audit.push(entry);
  }
  return entry;
}

export function randomId(prefix: string, bytes = 3): string {
  return `${prefix}-${randomBytes(bytes).toString("hex").toUpperCase()}`;
}

export function verifyAuditChain(events: AuditEvent[]): boolean {
  for (let i = 0; i < events.length; i++) {
    const e = events[i];
    const prev = i === 0 ? (e.prevHash ?? "genesis") : events[i - 1].hash;
    const expected = createHash("sha256").update(`${e.seq}|${e.at}|${e.event}|${e.detail}|${prev}`).digest("hex");
    if (e.hash !== expected || e.prevHash !== prev) return false;
  }
  return true;
}
