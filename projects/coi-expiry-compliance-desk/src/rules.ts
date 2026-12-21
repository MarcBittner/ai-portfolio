import type { Certificate, Coverage, Tenant } from "./data.ts";

export type Status = "compliant" | "expiring" | "noncompliant" | "expired" | "missing";
export const SEVERITY: Record<Status, number> = { compliant: 0, expiring: 1, noncompliant: 2, expired: 3, missing: 4 };
export const EXPIRING_DAYS = 30;

export interface Finding { coverage: Coverage; status: Status; detail: string }

export function daysBetween(fromIso: string, toIso: string): number {
  return Math.round((Date.parse(toIso) - Date.parse(fromIso)) / 86_400_000);
}

export function currentCertificate(certs: Certificate[], coverage: Coverage): Certificate | undefined {
  let best: Certificate | undefined;
  for (const c of certs) if (c.coverage === coverage && (!best || c.expiresOn > best.expiresOn)) best = c;
  return best;
}

export function evaluate(tenant: Tenant, certs: Certificate[], today: string): { status: Status; findings: Finding[] } {
  const findings: Finding[] = [];
  for (const req of tenant.requirements) {
    const cert = currentCertificate(certs, req.coverage);
    if (!cert) {
      findings.push({ coverage: req.coverage, status: "missing", detail: `No ${req.coverage} certificate on file.` });
      continue;
    }
    const days = daysBetween(today, cert.expiresOn);
    if (days < 0) findings.push({ coverage: req.coverage, status: "expired", detail: `${req.coverage} expired ${-days} days ago (${cert.expiresOn}).` });
    else if (cert.limit < req.minLimit) findings.push({ coverage: req.coverage, status: "noncompliant", detail: `${req.coverage} limit ${cert.limit.toLocaleString("en-US")} is below the required ${req.minLimit.toLocaleString("en-US")}.` });
    else if (days <= EXPIRING_DAYS) findings.push({ coverage: req.coverage, status: "expiring", detail: `${req.coverage} expires in ${days} days (${cert.expiresOn}).` });
    else findings.push({ coverage: req.coverage, status: "compliant", detail: `${req.coverage} current until ${cert.expiresOn}.` });
  }
  let status: Status = "compliant";
  for (const f of findings) if (SEVERITY[f.status] > SEVERITY[status]) status = f.status;
  return { status, findings };
}
