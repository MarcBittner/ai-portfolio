export type Fail = { rule: string; because: string };
export type QState = "untrue" | "out_of_date" | "no_answer" | "ready" | "waiting" | "sent" | "recall";

export type Summary = {
  id: string; name: string; kind: string; model: string; review: string; review_name: string; review_passed: boolean;
  total: number; blocked: number; untrue: number; recall: number; ready: number; waiting: number; sent: number;
  late: number; fails: Fail[];
};
export type Question = {
  topic: string; name: string; question: string; team: string; state: QState; answer: string; approved: string;
  false_claims: { draft: string; truth: string }[]; replacement: string; request_id: number | null;
  promise: { broken: boolean; text: string };
};
export type Rule = { id: string; text: string; by: string; on: boolean };
export type Fit = { model: string; name: string; weeks: number; fails: Fail[] };
export type Letter = {
  kind: string; day: string; model: string; answers: { topic: string; question: string; answer: string }[];
  withdrawn: { topic: string; answer: string }[]; promises: string[]; follow: { topic: string; date: string }[];
};
export type Customer = Summary & { model_id: string; rules: Rule[]; fit: Fit[]; questions: Question[]; letters: Letter[] };
export type Work = {
  id: number; team: string; name: string; customer_id: string; customer: string; model: string; left: number;
  finish: string; needed: string; late: boolean; escalated: boolean;
};
export type Desk = { today: string; library: number; customers: Summary[]; customer: Customer; queue: Work[] };
export type Note = { text: string; source: "model" | "rules"; label: string; reason: string };
