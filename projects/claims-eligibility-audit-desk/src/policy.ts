export type Role = "care_coordinator" | "billing_analyst" | "compliance_auditor";
export const ROLES: Role[] = ["care_coordinator", "billing_analyst", "compliance_auditor"];

export const CAN: Record<Role, { reveal: boolean; auditLog: boolean; migrate: boolean; sql: boolean }> = {
  care_coordinator: { reveal: true, auditLog: false, migrate: false, sql: false },
  billing_analyst: { reveal: true, auditLog: false, migrate: true, sql: true },
  compliance_auditor: { reveal: false, auditLog: true, migrate: false, sql: true },
};

export function parseRole(v: unknown): Role | undefined {
  return ROLES.find((r) => r === v);
}

export function maskName(name: string): string {
  return name
    .split(" ")
    .map((p, i) => (i === 0 ? p[0] + "***" : p[0] + "."))
    .join(" ");
}

export function maskDob(dob: string): string {
  return dob.slice(0, 4) + "-**-**";
}

export const MIN_REASON = 10;
export const ALERT_REVEALS = 3;
