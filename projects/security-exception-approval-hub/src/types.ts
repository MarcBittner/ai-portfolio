export type RequestType = "Policy exception" | "Access request" | "Incident report";
export type Sensitivity = "Internal" | "Confidential" | "Restricted";
export type Severity = "Low" | "Medium" | "High";
export type Status = "Waiting for analyst" | "Waiting for CISO" | "Approved" | "Rejected" | "Needs attention";
export type Group = "Requesters" | "Cyber Analysts" | "CISO" | "Department Leads";

export interface Person {
  id: string;
  name: string;
  group: Group;
  department: string;
}

export interface NewRequest {
  type: RequestType;
  title: string;
  system: string;
  sensitivity: Sensitivity;
  severity: Severity;
  days: number;
  justification: string;
}

export interface SecurityRequest extends NewRequest {
  id: string;
  requester: string;
  department: string;
  highRisk: boolean;
  status: Status;
  createdAt: number;
  dueAt: number;
  decidedAt?: number;
  expiresAt?: number;
  ticketId?: string;
  reminded?: boolean;
  escalated?: boolean;
  history: { at: number; who: string; what: string }[];
}

export interface RunStep {
  name: string;
  ok: boolean;
  detail: string;
}

export interface FlowRun {
  id: string;
  requestId: string;
  at: number;
  status: "Succeeded" | "Failed" | "Resubmitted";
  steps: RunStep[];
}

export interface Measure {
  name: string;
  value: string;
  dax: string;
}

export interface View {
  me: Person;
  people: Person[];
  now: number;
  ticketingDown: boolean;
  requests: (Omit<SecurityRequest, "justification"> & { justification: string | null; actions: ("approve" | "reject")[] })[];
  runs: FlowRun[] | null;
  alerts: { at: number; text: string }[] | null;
  tickets: { id: string; requestId: string; payload: Record<string, unknown> }[] | null;
  measures: Measure[];
  trend: { week: string; counts: Record<RequestType, number> }[];
}
