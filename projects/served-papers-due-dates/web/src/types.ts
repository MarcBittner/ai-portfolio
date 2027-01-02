export type Firm = "A" | "B";
export interface Session { firm: Firm; matter_id: string }
export interface PaperRef { id: string; key: string; label: string }
export interface Paper { id: string; title: string; text: string }
export interface Line {
  id: string;
  event: string;
  what: string;
  status: "settled" | "lawyer" | "waiting";
  day: string | null;
  days: string[];
  reason: string | null;
  cost: string | null;
  sentence: { paper_id: string; words: string } | null;
  how: [string, string][];
  rule: { name: string; url: string };
  stopped: { ai: string; rule: string; planted: boolean } | null;
  fingerprint: string;
  approved: string | null;
  moved_from: string | null;
  approval_lost: boolean;
}
export interface Matter {
  matter_id: string;
  firm: Firm;
  found: boolean;
  case: string;
  email: { from: string; to: string; sent: string; subject: string } | null;
  papers: PaperRef[];
  next: { key: string; label: string; arrived: boolean }[];
  lines: Line[];
  change: string | null;
  notes: { paper_id: string; words: string; why: string }[];
  recorded_on: string;
}
export interface Totals {
  bundles: number;
  dates: number;
  ai_wrong: number;
  settled_wrong: number;
  held_back: number;
  other: number;
}
