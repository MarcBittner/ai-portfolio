export type Email = { seller: string; to: string | null; lines: string[]; notes: string[] };
export type Option = { value: string; label: string; likely: boolean; email: Email | null; breaks: string[]; clash: string | null };
export type Point = {
  id: string; title: string; why: string; evidence: string[]; options: Option[]; suggestion: string | null; reason: string;
  sellers: { id: string; name: string }[]; answer: string | null; fits?: string[];
};
export type Seller = {
  id: string; name: string; market: string; to: string | null; waits_for: string[]; problem: string; ready: boolean;
  lines: { deal: string; text: string }[]; notes: string[];
};
export type Total = {
  owner_id: string; name: string; deals: number; amount: number; report_deals: number | null; report_amount: number | null; ok: boolean;
};
export type Result = {
  today: string; points: Point[]; settled: { id: string; text: string }[]; sellers: Seller[]; totals: Total[];
  counts: Record<string, number>; dropped: string[];
};
export type Files = Record<string, string>;
export type Answers = Record<string, string>;
export type StageAnswer = { value: string | null; why: string; source: "model" | "rule"; note: string };
