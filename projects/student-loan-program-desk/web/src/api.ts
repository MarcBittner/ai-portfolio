export type Check = { rule: string; result: string; detail: string };
export type Disclosure = {
  loan_amount: number; origination_fee: number; amount_financed: number; interest_rate: number; apr: number;
  monthly_payment: number; payments: number; deferral_months: number; total_of_payments: number;
  finance_charge: number; deferred_interest: number;
};
export type Decision = {
  outcome: string; amount: number; reasons: string[]; checks: Check[]; program_version: number;
  disclosure?: Disclosure; review_note?: string;
};
export type Event = { action: string; detail: string };
export type Application = {
  ref: string; applicant: string; program: string; school: string; status: string;
  facts: {
    state: string; enrollment: string; cost_of_attendance: number; other_aid: number; requested: number;
    credit_score: number; cosigner_score: number | null; debt_to_income: number;
  };
  decision: Decision | null; self_certified: boolean; earliest_disbursement: string | null; history: Event[];
};
export type Line = { on: string; what: string; amount: number; to_interest: number; to_principal: number };
export type Loan = {
  ref: string; borrower: string; school: string; program: string; original: number; rate: number;
  installment: number; first_due: string; attempts: number; history: Event[]; principal: number; interest: number;
  past_due: number; days_past_due: number; bucket: string; lines: Line[];
};
export type Settings = {
  states: string[]; min_score: number; max_dti: number; annual_limit: number; rate_bps: number; fee_bps: number;
  term_months: number; deferral_months: number;
};
export type Program = {
  code: string; name: string; school: string; version: number; settings: Settings;
  versions: { number: number; note: string }[];
};
export type ReportRow = {
  school: string; program: string; loans: number; disbursed: number; repaid: number; outstanding: number;
  late_30: number; capitalized: number; late_30_pct: number; difference: number;
};
export type State = {
  book_date: string; applications: Application[]; loans: Loan[]; programs: Program[]; report: ReportRow[];
  decline_reasons: Record<string, number>;
};

export async function getState(): Promise<State> {
  const r = await fetch("/api/state");
  if (!r.ok) throw new Error(`The server answered ${r.status}. Try again in a moment.`);
  return r.json();
}

export async function post<T = unknown>(url: string, body: object = {}): Promise<T> {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => null);
  if (!r.ok || data === null) throw new Error(data?.error ?? `The server answered ${r.status}. Try again.`);
  return data as T;
}

export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const label = (s: string) => ({ final_sent: "final disclosure sent", review: "needs review" })[s] ?? s;
