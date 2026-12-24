export type Status = "for_sale" | "pending" | "sold" | "off_market";
export type Hop = "feed" | "store" | "index" | "page";
export type Verdict = "wrong" | "conflict" | "in_time" | "right";

export interface Surface {
  id: "search" | "page" | "dashboard"; label: string; ver: number | null; status: Status | null; price: number | null;
  state: "right" | "wrong"; since: string | null; wrong_s: number;
}
export interface Fault { hop: Hop; cause: string; title: string; text: string; evidence: number[] }
export interface Home {
  home: string; address: string | null; verdict: Verdict; gone: boolean; harm: string; wrong_s: number;
  truth: { ver: number; status: Status | null; price: number | null; at: string };
  surfaces: Surface[]; faults: Fault[]; plan: { type: StepType; text: string }[]; late_message: string | null; lines: number[];
}
export type StepType = "evict" | "reindex" | "refetch";
export type Action =
  | { type: StepType; home: string }
  | { type: "redeliver"; home: string; guard: boolean }
  | { type: "repair"; homes: string[] };
export interface Result { message: string; fixed: boolean; from_line: number; home: string }
export interface Investigation {
  homes: Home[]; end: string; problems: { line: number; reason: string }[]; problem_count: number;
  log: Record<string, string>; log_lines: number; repaired_from: number; results: Result[];
}
export interface Option {
  changes: string[]; days: number; late: string[]; breaks: string[]; wrong_views: number; reads: number;
  read_multiple: number; in_reads: boolean;
}
export interface Comparison {
  options: Option[]; log_lines: number; reproduced: number; extra: number; first_difference: number | null;
  undecided: string[]; best: Option | null; met: boolean; changes: Record<string, { name: string; text: string }>;
  sql: Record<string, string>; parts: { change: string; late_without: string[] }[]; why: string[];
}
export interface Settings { read_limit: number; sweep_min: number; days: Record<string, number> }
