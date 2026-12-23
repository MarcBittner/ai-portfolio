export interface Txn { posted: string; amountCents: number; description: string }
export interface Row { id: string; profile: string; question: string; approved: boolean; amountCents: number; blocker: string | null }
export interface Check { code: "PAYCHECK" | "INCOME" | "OVERDRAFT" | "CUSHION"; passed: boolean; measured: string; needed: string; fix: string }
export interface Case {
  id: string; profile: string; question: string | null; balanceCents: number; asOf: string;
  incomeStatus: "VERIFIED_PAYROLL" | "VERIFIED_BANK" | "VARIABLE" | "STOPPED" | "NOT_FOUND";
  pay: { name: string; frequencyDays: number; typicalCents: number; nextPay: string; deposits: Txn[] } | null;
  monthlyCents: number; ignored: Txn[]; payrollConnected: boolean;
  decision: { approved: boolean; amountCents: number; repayOn: string | null; checks: Check[] };
  advance: { amountCents: number; repayOn: string } | null; reply: string;
}
export interface Totals { members: number; approved: number; late: number; advancedCents: number; lateCents: number; approvalRate?: number }
export interface Difference { value: number; low: number; high: number }
export interface Report {
  replayLive: Totals; replayCandidate: Totals; newlyApproved: string[]; newlyDeclined: string[];
  armLive: Totals; armCandidate: Totals; approval: Difference; late: Difference; verdict: string;
}
export interface Rule { minMonthlyCents: number; maxNegativeDays: number; cushionCents: number; maxPercentOfPay: number }
