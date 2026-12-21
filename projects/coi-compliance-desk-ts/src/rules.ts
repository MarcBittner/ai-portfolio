import type { Certificate, Status, Tenant } from "./types.ts";

const DAY = 86_400_000;

export function daysUntil(expiresOn: string, today: string): number {
  return Math.round((Date.parse(expiresOn) - Date.parse(today)) / DAY);
}

export function addDays(date: string, n: number): string {
  return new Date(Date.parse(date) + n * DAY).toISOString().slice(0, 10);
}

export interface Evaluation {
  status: Status;
  reasons: string[];
}

export function evaluate(cert: Certificate, tenant: Tenant, today: string): Evaluation {
  const reasons: string[] = [];
  const req = tenant.requirements.find((r) => r.coverage === cert.coverage);
  if (!req) return { status: "non_compliant", reasons: [`${tenant.name} does not accept ${cert.coverage} certificates`] };
  const days = daysUntil(cert.expiresOn, today);
  if (days < 0) return { status: "expired", reasons: [`expired ${-days} day${days === -1 ? "" : "s"} ago`] };
  if (cert.limit < req.minLimit) reasons.push(`limit ${cert.limit.toLocaleString("en-US")} is below the required ${req.minLimit.toLocaleString("en-US")}`);
  if (req.additionalInsured && !cert.additionalInsured) reasons.push(`${tenant.name} is not named as additional insured`);
  if (reasons.length) return { status: "non_compliant", reasons };
  if (days <= tenant.expiringWithinDays) return { status: "expiring", reasons: [`expires in ${days} day${days === 1 ? "" : "s"}`] };
  return { status: "compliant", reasons: [] };
}

export function statusFilter(status: Status, tenant: Tenant, today: string): Record<string, unknown> | null {
  const horizon = addDays(today, tenant.expiringWithinDays);
  if (status === "expired") return { expiresOn: { $lt: today } };
  if (status === "expiring") return { expiresOn: { $gte: today, $lte: horizon } };
  return null;
}
