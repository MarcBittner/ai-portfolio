export type Coverage = "general_liability" | "workers_comp" | "auto" | "umbrella";
export type Status = "compliant" | "expiring" | "expired" | "non_compliant";

export interface Requirement {
  coverage: Coverage;
  minLimit: number;
  additionalInsured: boolean;
}

export interface Tenant {
  id: string;
  name: string;
  kind: "company" | "government";
  requirements: Requirement[];
  expiringWithinDays: number;
}

export interface Certificate {
  _id: string;
  tenantId: string;
  vendor: string;
  coverage: Coverage;
  limit: number;
  additionalInsured: boolean;
  expiresOn: string;
  renewalRequestedOn?: string;
}

export interface AuditEvent {
  _id: string;
  tenantId: string;
  at: string;
  actor: string;
  action: string;
  certificateId: string;
  detail: string;
  prev: string;
  hash: string;
}
