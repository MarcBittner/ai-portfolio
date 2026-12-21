export function allowedDowntimeSeconds(targetPct: number, days = 30): number {
  return Math.round(days * 86400 * (1 - targetPct / 100) * 10) / 10;
}

export interface BudgetInput {
  targetPct: number;
  totalRequests: number;
  failedRequests: number;
}

export function burn(i: BudgetInput) {
  const successPct = i.totalRequests ? (1 - i.failedRequests / i.totalRequests) * 100 : 100;
  const allowedFailRatio = 1 - i.targetPct / 100;
  const consumed = i.totalRequests ? i.failedRequests / i.totalRequests / allowedFailRatio : 0;
  return {
    successPct: Math.round(successPct * 1000) / 1000,
    monthlyBudgetSeconds: allowedDowntimeSeconds(i.targetPct),
    budgetConsumedPct: Math.round(consumed * 1000) / 10,
    meetsTarget: successPct >= i.targetPct,
  };
}
