export function allowedDowntimeSeconds(targetPct: number, days = 30): number {
  return Math.round(days * 86400 * (1 - targetPct / 100) * 10) / 10;
}

export function burn(downtimeSeconds: number, targetPct: number, days = 30) {
  const budget = allowedDowntimeSeconds(targetPct, days);
  const used = (downtimeSeconds / budget) * 100;
  return {
    monthlyBudgetSeconds: budget,
    downtimeSeconds: Math.round(downtimeSeconds * 10) / 10,
    budgetUsedPct: Math.round(used * 10) / 10,
    withinBudget: used <= 100,
  };
}
