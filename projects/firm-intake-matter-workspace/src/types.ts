export const MATTER_TYPES = ["Personal injury", "Employment", "Contract dispute", "Landlord-tenant", "Intellectual property"] as const;
export type MatterType = (typeof MATTER_TYPES)[number];

export type Extracted = {
  client: string | null;
  adverse: string | null;
  matterType: MatterType | null;
  incidentDate: string | null;
  summary: string;
};

export type Conflict = { kind: "adverse-to-existing-client" | "client-is-existing-adverse-party"; party: string; matterId: string; hard: boolean };

export type Deadline = { basis: string; years: number; date: string; daysLeft: number } | null;

export type Role = "partner" | "paralegal";
export type Session = { tenantId: string; tenantName: string; userId: string; userName: string; role: Role };
