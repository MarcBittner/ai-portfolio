export type FileName = "patients" | "diagnoses" | "treatments" | "labs" | "notes";
export type Workspace = {
  name: string; agreement: string; terms: string; terraform: string; manifest: string;
  files: Partial<Record<FileName, string>>;
};
export type Sample = { id: string; workspace: Workspace; resent: Pick<Workspace, "files" | "manifest"> | null };
export type Choices = Record<string, string>;
export type Study = {
  icd_prefix: string; age_min: number; age_max: number; treatment_days: number | null;
  lab_min: number | null; ecog_max: number | null; min_patients: number;
};
export type Lead = { legal_days: number; privacy_days: number; hospital_days: number };
export type Finding = {
  id: string; title: string; state: "open" | "treated" | "met"; found: string; where: string; action: string;
  kind: "terraform" | "paper" | "resend" | "edit" | "landing" | null; clause: string | null; signed: string | null;
};
export type Brief = { days: number; enough: boolean; eligible: number | null; unknown: number | null; why: string };
export type Option = Brief & { id: string; label: string; active: boolean; best: boolean };
export type Count = {
  total: number | null; eligible: number | null; unknown: number | null; excluded: number | null;
  steps: { name: string; left: number | null }[]; sql: string;
};
export type Message = { to: string; subject: string; body: string };
export type Check = {
  state: "hold" | "ready"; findings: Finding[]; choices: Choices; options: Record<string, Option[]>;
  plan: Brief; best: Brief; is_best: boolean; terraform_diff: string; count: Count; smallest: number;
  messages: Message[]; drafts: Record<string, string>; fingerprint: string;
};
export type Survivor = { note: string; type: string; text: string; found: { seen: string; why: string }[] };
export type Record_ = {
  hospital: string; cleared_at: string; rows: Record<string, { received: number; cleared: number; held_back: number }>;
  [key: string]: unknown;
};
export type Release =
  | { status: "hold"; waiting: string[] }
  | { status: "stopped"; survivors: Survivor[]; checked: number }
  | { status: "released"; record: Record_; count: Count; sample: { note: string; sent: string; cleaned: string }[] };
export type Problem = { where: string; message: string };
