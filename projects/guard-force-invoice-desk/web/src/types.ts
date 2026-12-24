export type Seg = [number, number, string];
export type Case = { tables: Record<string, string>; terms: Record<string, string | number>; rulings: object[] };
export type Finding = {
  id: string; kind: "hold" | "gap" | "dispute"; reason: string; title: string; line: string | null; officer: string | null;
  post: string; post_name: string; critical: boolean; cents: number; minutes: number; when: string; text: string;
  facts: [string, string][]; missing: string[]; windows: [string, string][];
  lanes: { from: number; to: number; ordered: Seg[]; billed: Seg[]; record: Seg[]; result: Seg[] };
};
export type Step = { code: "none" | "warning" | "cure"; title: string; reasons: string[] };
export type Post = {
  code: string; name: string; site: string; critical: boolean; ordered: number; covered: number; unqualified: number;
  unproven: number; open: number; segments: Seg[];
};
export type Review = {
  money: { billed: number; payable: number; disputed: number; held: number; credit: number; credit_capped: boolean; pay_now: number };
  cover: { fill: number; critical_uncovered: number; ordered: number }; step: Step; findings: Finding[]; posts: Post[];
  credits: { post: string; when: string; minutes: number; cents: number }[];
  worst: { disputed: number; pay_now: number; credit: number; fill: number; step: Step };
  notes: string[]; invoice: string; period: [number, number]; period_text: [string, string]; budget: number | null; decide_by: string;
};
export type Change = {
  about: string; pay_now: number; disputed: number; held: number; credit: number; fill: [number, number]; step: [string, string];
};
export type Problem = { table: string; row: number; message: string; field?: string };
export type Letter = { text: string; by_model: boolean; source: string; checked: string };
