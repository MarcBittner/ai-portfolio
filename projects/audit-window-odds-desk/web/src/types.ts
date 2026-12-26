export type Contract = { customer: string; yearly: number; at_risk: number; why: string };
export type Plan = {
  start: string; end: string; fixes: string[]; days: number; qualified: number; clean: number; gap: number;
  report: string; at_risk: number; left_out: number; contracts: Contract[];
};
export type Rec = { id: string; day: string; what: string; reason: string };
export type Control = {
  id: string; name: string; rule: string; criteria: string; iso: string; fix: string; days: number; works_from: string;
  qualifies: boolean; population: number; failures: number; failed: number; coming: number; sample: number;
  clean: number; noted: number; fails: number; weeks: [number, number][]; records: Rec[]; fixable: boolean;
};
export type Asked = { customer: string; saves: number; at_risk: number; start: string; end: string; gap: number; left_out: number; fixes: string[] };
export type Desk = {
  forbid_gap: string[]; chosen: Plan; planned: Plan; best: Plan; ask: Asked | null; tried: number; over_budget: boolean;
  starts: string[]; ends: string[]; first: string; last: string; today: string; controls: Control[]; board: string[];
};
export type Files = { changes: string; leavers: string; findings: string; vendors: string; contracts: string };
export type Settings = {
  today: string; last_report_end: string; start: string; end: string; budget: string; largest_sample: string;
  longest_gap: string; report_after: string; days: Record<string, string>;
};
export type Choice = { start: string; end: string; fixes: string[] };
