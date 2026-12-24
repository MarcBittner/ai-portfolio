export type Cite = { section: string; title: string; source: string; version_id: string; text: string };
export type Trail = {
  source: string; start: string; until: string | null; applies_by: "action" | "application"; state: string; text: string;
};
export type Outcome = "answered" | "not covered" | "needs application date" | "conflict" | "rescinded";
export type Case = { question: string; program: string; action_date: string; application_date: string | null };
export type Answer = Case & {
  outcome: Outcome; answer: string; quote: string; section: string | null; title: string | null; source: string | null;
  version_id: string | null; text: string; trail: Trail[]; rivals: Cite[]; written_by: "rules" | "model"; model_name?: string;
  model_note: string; model_called: boolean; sent: string; removed: string[]; read: string[];
  plain: (Cite & { wordings: number; gap: number; state: "in force" | "wrong" | "unclear" }) | null;
};
export type Given = Answer & { id: number; correctedBy?: number };
export type Check = { state: "Still right" | "Out of date"; now_source: string | null; now_text: string };
export type Doc = { source: string; issued: string; sections: string[]; text: string };
export type Sample = {
  programs: string[]; cases: (Case & { label: string })[]; next_notice: string; answers: Given[]; first: Answer;
  documents: Doc[]; model: boolean;
};
export type ReleaseRow = {
  question: string; program: string; action_date: string; application_date: string | null; want: string; got: string;
  plain: string; result: string; plain_right: boolean;
};
export type Release = { rows: ReleaseRow[]; total: number; right: number; stale: number; plain_right: number; newest_right: number };
