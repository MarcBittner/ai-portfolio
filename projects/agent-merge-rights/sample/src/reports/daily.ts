export interface CallSummary {
  callId: string;
  startedAt: number;
  durationMs: number;
  handledBy: Handler;
  costCents: number;
}

export type Handler = "assistant" | "person" | "nobody";

export interface DailyReport {
  calls: number;
  automated: number;
  automatedPercent: number;
  minutes: number;
  costCents: number;
  busiestHour: number;
  longest: string;
}

export const HOUR_MS = 3_600_000;
export const MINUTE_MS = 60_000;

export function busiestHour(calls: CallSummary[], dayStart: number): number {
  const perHour = new Array<number>(24).fill(0);
  for (const call of calls) {
    const hour = Math.floor((call.startedAt - dayStart) / HOUR_MS);
    if (hour >= 0 && hour < 24) perHour[hour] = (perHour[hour] ?? 0) + 1;
  }
  let best = 0;
  for (let hour = 1; hour < 24; hour += 1) {
    if ((perHour[hour] ?? 0) > (perHour[best] ?? 0)) best = hour;
  }
  return best;
}

export function billedMinutes(durationMs: number): number {
  if (durationMs <= 0) return 0;
  return Math.ceil(durationMs / MINUTE_MS);
}

export function dailyReport(calls: CallSummary[], dayStart: number): DailyReport {
  let automated = 0;
  let minutes = 0;
  let costCents = 0;
  let longest: CallSummary | null = null;
  for (const call of calls) {
    if (call.handledBy === "assistant") automated += 1;
    minutes += billedMinutes(call.durationMs);
    costCents += call.costCents;
    if (longest === null || call.durationMs > longest.durationMs) longest = call;
  }
  return {
    calls: calls.length,
    automated,
    automatedPercent: calls.length === 0 ? 0 : Math.round((automated / calls.length) * 100),
    minutes,
    costCents,
    busiestHour: busiestHour(calls, dayStart),
    longest: longest === null ? "" : longest.callId,
  };
}

export function trend(today: number, yesterday: number): string {
  if (yesterday === 0) return "no comparison";
  const percent = Math.round(((today - yesterday) / yesterday) * 100);
  if (percent > 5) return `up ${percent} %`;
  if (percent < -5) return `down ${-percent} %`;
  return "about the same";
}

export function toCsv(calls: CallSummary[]): string {
  const rows = calls.map((call) => `${call.callId},${call.handledBy},${billedMinutes(call.durationMs)},${call.costCents}`);
  return ["call,handled by,minutes,cost in cents", ...rows].join("\n");
}
