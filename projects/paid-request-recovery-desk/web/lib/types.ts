export type Row = Record<string, string>;
export type Tables = Record<string, Row[]>;
export type Settings = {
  as_of: string;
  project_minutes: number;
  invoice_minutes: number;
  email_minutes: number;
  deal_minutes: number;
  language_map: string;
};
export type Entry = { request_id: string; op: string; state: string; text: string; ref?: string };
export type Choice = { op: string; label: string; needs?: string } & Record<string, string>;
export type Break = {
  kind: string;
  title: string;
  why: string;
  owner: string;
  steps: { op: string; label: string }[];
  choices: Choice[];
};
export type Station = { system: string; state: "ok" | "bad" | "none"; lines: string[] };
export type Item = {
  request_id: string;
  client: string;
  service: string;
  pair: string;
  needed_by: string;
  date_passed: boolean;
  paid: string;
  breaks: Break[];
  trail: Station[];
  safe: boolean;
};
export type Fit = { conditions: string[]; broken_inside: number; inside: number; broken_outside: number; outside: number };
export type Cause = Fit & {
  found: boolean;
  why: string;
  broken: number;
  paid: number;
  first?: string;
  last?: string;
  others: Fit[];
  next: string[];
};
export type Report = {
  items: Item[];
  unplaced_payments: Row[];
  summary: {
    requests: number;
    broken: number;
    healthy: number;
    waiting_for_payment: number;
    paid_no_project: number;
    money_no_project: string;
    safe: number;
    for_people: number;
  };
};
export type View = {
  tables: Tables;
  settings: Settings;
  journal: Entry[];
  report: Report;
  cause: Cause;
  notes: { team: string; count: number; text: string }[];
  open_question: boolean;
  stopped?: boolean;
};
export type Outcome = Record<"right" | "second_project" | "refused" | "date_passed", number> & { held?: number };
export type Comparison = { requests: number; replay: Outcome; plan: Outcome };
export type Logins = {
  logins: number;
  opened: number;
  leaks: { project_id: string; opened_by: string; belongs_to: string; since: string; request_id: string }[];
  no_request: string[];
  clients: { client: string; opens: number; wrong: number }[];
  query: string;
};
