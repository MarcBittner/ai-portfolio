export type Away = { start: string; end: string; why: string };
export type Person = { name: string; knows: string[]; away: Away[] };
export type SupportWeek = { monday: string; person: string };
export type PromiseRow = { id: string; name: string; to: string; due: string };
export type Piece = { what: string; days: number };
export type Handover = { id: string; what: string; team: string; due: string; arrived: boolean; workaround: Piece | null };
export type Item = {
  id: string; title: string; promise: string; area: string; owner: string; reviewer: string; days: number;
  after: string[]; handover: string | null; cut: Piece | null;
};
export type Decision = { en: string; fr: string; event: boolean };
export type Plan = {
  today: string; hold_at: number; review_days: number; support_share: number; learning_factor: number;
  people: Person[]; support: SupportWeek[]; promises: PromiseRow[]; handovers: Handover[]; items: Item[];
  history: { title: string; estimate: number; actual: number }[]; past_handovers: { team: string; days_late: number }[];
  decisions: Decision[];
};
export type Saved = { plan: Plan; past: Plan[]; promise: string | null };
export type Move = Record<string, string | number>;
export type Option = {
  moves: Move[]; steps_en: string[]; chances: Record<string, number>; gain: number; days_earlier: number;
  safe_date: string | null; breaks: string[]; verdict: "holds" | "breaks" | "helps"; price_words: string;
};
export type PromiseState = {
  id: string; name: string; to: string; due: string; chance: number; holds: boolean;
  safe_date: string | null; early: string | null; late: string | null;
};
export type Review = {
  plan: Plan;
  promise: string; chance: number; holds: boolean; safe_date: string | null; promises: PromiseState[];
  causes: { kind: string; chance: number; gain: number; en: string; if: string }[];
  handovers: { id: string; what: string; team: string; due: string; needed_by: string | null; spare_days: number | null;
    in_time: number; record: number[]; record_source: string }[];
  options: Option[]; tried: number; recommended: Option | null; why: string[]; decide_by: string | null;
  people: { name: string; need: number; has: number; until: string | null; knows: string[]; only_one_for: string[] }[];
  board: { days: string[]; rows: { id: string; title: string; promise: string; owner: string; reviewer: string;
    build: number[]; review: number[]; arrival: number | null; due: number }[] };
  basis: { runs: number; finished: number; source: string; middle: number; worst: number };
  note: { en: string; fr: string };
};
