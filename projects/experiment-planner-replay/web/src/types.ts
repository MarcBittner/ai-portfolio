export interface Card {
  id: string; title: string; factors: string[]; names: Record<string, string>; ranges: [number, number][]; target: number; kept: number | null;
  has_kept: boolean; runs: number; batch: number; open_slots: number; result_name: string; kept_name: string;
}
export interface Start { campaigns: Card[]; model: boolean; example: string }
export interface Run {
  id: string; team: string; team_week: number; week: number; settings: number[]; result: number | null; kept: number | null; allowed: boolean; reached: boolean;
}
export interface Now { weeks: string[][]; runs: Run[]; line: (number | null)[]; reached: number | null; left: number; day: string }
export interface Path { line: (number | null)[]; reached: number | null }
export interface Opened { card: Card; now: Now; chance: number | null; team: Path; optimizer: Path }
export interface Claim {
  key: string; factor: string; low: number; high: number; why: string; cites: string[]; by: "note" | "runs" | "model" | "you";
  verdict: "keep" | "drop" | "wait"; code: string; reason: string;
}
export interface Pick { settings: number[]; mean: number | null; sd: number | null; allowed: number | null; open: boolean; claims: number[] }
export interface Note { id: string; title: string; published: string; text: string }
export interface Plan {
  week: number; day: string; claims: Claim[]; picks: Pick[]; notes: Note[]; withheld: Note[];
  who: { proposer: "rules" | "model"; reviewer: "rules" | "model"; model: string; trouble: string };
}
export interface Score {
  id: string; title: string; team: number | null; chance: number | null; weeks: { agents: number[]; optimizer: number[] }; leaked: number | null; papers: number; refuted: number;
}
export interface Which { campaign: string; csv: string; target: number | null; kept: number | null }
export interface Idea { factor: string; low: number; high: number; cites: string[] }
