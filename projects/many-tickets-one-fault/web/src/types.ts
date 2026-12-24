export type Files = Record<string, string>;
export type Change = { target: string; text: string };
export type Suggestion = Change & { why: string; before: string; then: string };
export type Step = { stage: string; text: string; ok: boolean };
export type Trace = { asset: string; steps: Step[]; checks: { name: string; ok: boolean }[] };
export type Device = { asset: string; user: string; type: string; ticket?: boolean };
export type Fault = {
  letter: string; kind: string; title: string; why: string; where: string; visit: boolean; reply: string;
  fix: Suggestion | null; shortcut: Suggestion | null; tickets: string[]; devices: Device[];
  evidence: { file: string; line: number; text: string }[]; trace: Trace | null;
};
export type Ticket = {
  id: string; opened: string; asset: string; text: string; user: string; reply: string;
  state: "fault" | "clean" | "fixed" | "unchecked" | "unknown"; letter: string | null; trace: Trace | null;
};
export type Port = {
  name: string; up: boolean; status: string; assets: string[]; letter: string | null; uplink: boolean; vlan: string;
};
export type Report = {
  faults: Fault[]; tickets: Ticket[]; switches: { name: string; core: boolean; ports: Port[] }[];
  policy: { check: string; total: number; open: string[]; port: string; to: string }[];
  drift: { asset: string; recorded: string; seen: string }[];
  unlisted: { mac: string; switch: string; port: string; vlan: number }[];
  gaps: string[]; devices: number; down: number; targets: string[];
};
export type Rehearsal = Change & {
  verdict: "safe" | "step" | "refused" | "no_effect" | "not_tested";
  lines: { text: string; level: "ok" | "note" | "warning" | "error"; message: string }[];
  fixed: Device[]; fixed_tickets: string[]; broken: (Device & { checks: string[]; why: string })[];
  opened: { check: string; assets: string[]; to: string; port: string }[]; conflicts: string[]; lost_switches: string[];
  next_faults: { kind: string; title: string; devices: string[] }[];
  rollback: { text: string; proven: boolean; note: string } | null; record: string;
};
export type Problem = { file: string; line: number; message: string };
