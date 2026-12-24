import { type DailyReport, trend } from "./daily";

export interface WeeklyReport {
  calls: number;
  automatedPercent: number;
  costPerCallCents: number;
  bestDay: number;
  callTrend: string;
}

export function sumOf(days: DailyReport[], pick: (day: DailyReport) => number): number {
  let sum = 0;
  for (const day of days) sum += pick(day);
  return sum;
}

export function bestDay(days: DailyReport[]): number {
  let best = 0;
  days.forEach((day, index) => {
    if (day.automatedPercent > (days[best]?.automatedPercent ?? 0)) best = index;
  });
  return best;
}

export function weeklyReport(days: DailyReport[], lastWeekCalls: number): WeeklyReport {
  const calls = sumOf(days, (day) => day.calls);
  const automated = sumOf(days, (day) => day.automated);
  return {
    calls,
    automatedPercent: calls === 0 ? 0 : Math.round((automated / calls) * 100),
    costPerCallCents: calls === 0 ? 0 : Math.round(sumOf(days, (day) => day.costCents) / calls),
    bestDay: bestDay(days),
    callTrend: trend(calls, lastWeekCalls),
  };
}

export function weeklyText(report: WeeklyReport): string {
  return [
    `${report.calls} calls, ${report.callTrend} on last week.`,
    `The assistant finished ${report.automatedPercent} % of them.`,
    `A call cost ${report.costPerCallCents} cents.`,
  ].join(" ");
}
