export type Kind = "adverse_event" | "quality_complaint" | "special_situation";
export type Report = { kind: Kind; label: string; desk: string; why?: string; quote: string; quotes?: string[] };
export type Safety = {
  reports: Report[];
  elements: { patient: string | null; reporter: string; product: string | null; event: string | null };
  serious: string | null;
  to_ask: string[];
};
export type Claim = {
  claim: string; verdict: "right" | "wrong" | "not_in_text"; source: string | null; approved: string | null; why: string;
  higher: number | null;
};
export type Check = {
  verdict: "right" | "wrong" | "left_out" | "not_in_text" | "no_claim";
  claims: Claim[];
  left_out: { text: string; source: string }[];
};
export type Clock = { due: string; late: boolean; minutes: number; day_15: string };
export type Conversation = {
  id: string; at: string; market: string; country: string; who: string; question: string; answer: string; served: string;
  sent_to_safety: string | null; check: Check; safety: Safety; clock: Clock | null; cause: string | null;
  deviation: string | null; severity: string | null; in_force: string | null; served_in_force: boolean;
  correct_by: string | null; letter: string | null;
};
export type Deviation = {
  key: string; cause: string; name: string; text: string; doc: string; title: string; severity: string; affected: string[];
};
export type Doc = {
  id: string; version: number; label: string; title: string; sentences: string[]; in_force: Record<string, [string, string | null]>;
};
export type Desk = {
  now: string; limit: Limit; product: string; countries: Record<string, string>; severity_rule: string; queue: string[];
  conversations: Conversation[]; deviations: Deviation[]; documents: Doc[]; model: boolean;
  fixes: Record<string, { name: string; what: string }>;
};
export type Limit = "business_day" | "24h";
export type LookBack = Omit<Deviation, "affected"> & {
  wrong: Conversation[]; right: Conversation[]; near_miss: Conversation[]; checked: number;
  keyword: { term: string; hits: number; fine: number; missed: string[] } | null;
  search: { id: string; ranked: { doc: string; title: string; score: number; words: number }[] };
};
export type Sent = { state: "right" | "wrong" | "person"; served: string | null; answer: string | null };
export type Outcome = "cured" | "still_wrong" | "broken" | "lost" | "same";
export type Replay = {
  fix: string; name: string; what: string; passes: boolean; reasons: string[]; other_causes: string[];
  counts: { replayed: number; wrong_before: number; wrong_after: number; ours: number; cured: number; broken: number; lost: number; since: number };
  rows: { id: string; country: string; outcome: Outcome; ours: boolean; before: Sent; after: Sent }[];
};
export type SecondRead = { source: "rules" | "model"; note: string; added: Report[] };
export type Decisions = {
  handed_over: string[]; corrected: string[]; answer_set_aside: Record<string, string>; safety_set_aside: Record<string, string>;
  fix: Record<string, string>; tried: Record<string, string[]>; looked: string[]; closed: Record<string, string>;
};
