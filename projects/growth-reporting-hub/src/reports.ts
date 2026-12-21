import { APPS, CLIENTS, ROWS, type Row } from "./data.ts";

export type GroupBy = "CHANNEL" | "APP" | "CREATIVE" | "DAY";
export interface Scope { clientId: string }
export interface View { groupBy: GroupBy; appId?: string | null; channel?: string | null; days: number; hideRevenue?: boolean }

export class ScopeError extends Error {}

export function scopeFor(clientId: string): Scope {
  if (!CLIENTS.some((c) => c.id === clientId)) throw new ScopeError(`unknown client "${clientId}"`);
  return { clientId };
}

export function rowsInScope(scope: Scope, view: Pick<View, "appId" | "channel" | "days">): Row[] {
  if (view.appId) {
    const app = APPS.find((a) => a.id === view.appId);
    if (!app || app.clientId !== scope.clientId) throw new ScopeError(`app "${view.appId}" is not in this client's scope`);
  }
  const days = new Set([...new Set(ROWS.map((r) => r.date))].sort().slice(-Math.min(Math.max(view.days, 1), 60)));
  return ROWS.filter(
    (r) => r.clientId === scope.clientId && days.has(r.date) && (!view.appId || r.appId === view.appId) && (!view.channel || r.channel === view.channel),
  );
}

export interface ReportLine {
  key: string; label: string; spend: number; installs: number; cpi: number; ctr: number;
  trials: number; subs: number; revenue: number | null; roas: number | null;
}

const r2 = (n: number) => Math.round(n * 100) / 100;

export function report(scope: Scope, view: View): ReportLine[] {
  const rows = rowsInScope(scope, view);
  const groups = new Map<string, Row[]>();
  for (const r of rows) {
    const key = view.groupBy === "CHANNEL" ? r.channel : view.groupBy === "APP" ? r.appId : view.groupBy === "CREATIVE" ? r.creativeId : r.date;
    (groups.get(key) ?? groups.set(key, []).get(key)!).push(r);
  }
  const label = (k: string) => (view.groupBy === "APP" ? (APPS.find((a) => a.id === k)?.name ?? k) : k);
  return [...groups.entries()]
    .map(([key, rs]) => {
      const sum = (f: (r: Row) => number) => rs.reduce((s, r) => s + f(r), 0);
      const spend = sum((r) => r.spend), installs = sum((r) => r.installs), impressions = sum((r) => r.impressions), clicks = sum((r) => r.clicks);
      const revenue = sum((r) => r.revenue);
      return {
        key, label: label(key), spend, installs, cpi: installs ? r2(spend / installs) : 0, ctr: impressions ? r2((clicks / impressions) * 100) : 0,
        trials: sum((r) => r.trials), subs: sum((r) => r.subs),
        revenue: view.hideRevenue ? null : revenue, roas: view.hideRevenue ? null : spend ? r2(revenue / spend) : 0,
      };
    })
    .sort((a, b) => (view.groupBy === "DAY" ? a.key.localeCompare(b.key) : b.spend - a.spend));
}

export interface Projection {
  history: { date: string; spend: number }[];
  forecast: { date: string; spend: number; low: number; high: number }[];
  monthEndTotal: number; monthToDate: number; slopePerDay: number;
}

export function projection(scope: Scope, appId: string | null | undefined, horizon = 17): Projection {
  const daily = report(scope, { groupBy: "DAY", appId, days: 60 });
  const history = daily.map((d) => ({ date: d.key, spend: d.spend }));
  const fit = history.slice(-28);
  const n = fit.length;
  const mx = (n - 1) / 2;
  const my = fit.reduce((s, p) => s + p.spend, 0) / n;
  let sxy = 0, sxx = 0;
  fit.forEach((p, i) => { sxy += (i - mx) * (p.spend - my); sxx += (i - mx) ** 2; });
  const slope = sxy / sxx;
  const icpt = my - slope * mx;
  const sd = Math.sqrt(fit.reduce((s, p, i) => s + (p.spend - (icpt + slope * i)) ** 2, 0) / (n - 2));
  const last = new Date(`${history[history.length - 1].date}T00:00:00Z`);
  const forecast = Array.from({ length: horizon }, (_, k) => {
    const d = new Date(last);
    d.setUTCDate(d.getUTCDate() + k + 1);
    const spend = Math.max(0, icpt + slope * (n + k));
    const band = 1.64 * sd * Math.sqrt(1 + (k + 1) / n);
    return { date: d.toISOString().slice(0, 10), spend: Math.round(spend), low: Math.round(Math.max(0, spend - band)), high: Math.round(spend + band) };
  });
  const month = history[history.length - 1].date.slice(0, 7);
  const monthToDate = history.filter((h) => h.date.startsWith(month)).reduce((s, h) => s + h.spend, 0);
  const rest = forecast.filter((f) => f.date.startsWith(month)).reduce((s, f) => s + f.spend, 0);
  return { history, forecast, monthEndTotal: monthToDate + rest, monthToDate, slopePerDay: r2(slope) };
}
