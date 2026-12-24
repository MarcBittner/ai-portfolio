export type Decision = "take" | "wait" | "back" | "decline" | "replace" | "personal";
export type LimitId = "engineer" | "security" | "support";

export interface Form {
  id: string; name: string; builder: string; department: string; purpose: string;
  people: number; audience: "builder" | "team" | "company" | "customers";
  data: "none" | "internal" | "personal" | "regulated"; action: "reads" | "drafts" | "writes";
  hours: number; measured: boolean; revenue: number; run_cost: number; live: boolean; backup: string; covered_by: string;
}
export interface Acceptance { app: string; control: string; approver: string; until: string; instead: string; covers: string[] }
export type Files = Record<string, string>;
export interface State {
  today: string;
  limits: Record<LimitId, number>;
  rates: { staff: number; engineer: number; unmeasured: number };
  approved_hosts: string[];
  acceptances: Acceptance[];
  pins: string[];
  forms: Record<string, Partial<Form>>;
  sources: Record<string, { version?: string; files?: Files }>;
  added: { form: Form; files: Files }[];
}
export interface Row {
  id: string; name: string; builder: string; purpose: string; decision: Decision; why: string; tier: number; form_tier: number;
  engineer: number; security: number; support: number; net: number; live: boolean; release: "blocked" | "conditions" | "ready";
  pinned: boolean; stop: boolean; gaps: number;
}
export interface Place { file: string; line: number }
export interface Board {
  today: string; rows: Row[]; waiting: number; value: number;
  stops: { id: string; name: string; people: number; findings: (Place & { message: string })[] }[];
  accepted: { app: string; name: string; control: string; title: string; by: string; until: string; instead: string; hours: number;
    note: string; state: "active" | "ended" | "closed"; days: number }[];
  limits: { id: LimitId; name: string; used: number; have: number }[];
  levers: { limit: LimitId; extra: number; gain: number; adds: string[]; drops: string[] }[];
  pin_cost: number; pin_pushes_out: string[];
  impossible: { limit: LimitId; name: string; needs: number; have: number }[];
}
export interface Finding extends Place { message: string; text: string; key: string }
export interface Check {
  id: string; title: string; hours: number; fixer: "engineer" | "builder"; state: "open" | "proven" | "not needed" | "not read" | "accepted";
  findings: Finding[]; proof: string; note: string; may_accept: boolean;
  accepted: (Acceptance & { by: string }) | null;
}
export interface Detail {
  form: Form; version: string; tier: { tier: number; form_tier: number; reasons: { tier: number; text: string; source: "form" | "code"; at: Place | null }[] };
  tier_name: string; checks: Check[]; engineer: number; later_hours: number; security: number; support: number;
  worth: { claimed: number; gain: number; run: number; support: number; once: number; net: number };
  differs: { what: string; form: string; code: string; gap: boolean; at: Place | null }[];
  release: Row["release"]; decision: Decision; why: string; stop: boolean; files: Files; note: string;
  claims: { id: string; said: string; held: boolean; found: string }[];
  next_version: { version: string; label: string } | null; max_days: number;
}
export interface Rules {
  controls: { id: string; title: string; tier: number; until: number; hours: number; fixer: string }[];
  tiers: { tier: number; name: string; security: number; support: number; max_days: number; approver: string }[];
}
export interface Note { text: string; by: "model" | "rules"; why: string }
