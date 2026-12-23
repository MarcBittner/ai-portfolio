import type { Gauge, Hazard, State } from "./types";

export const HAZARD: Record<Hazard, string> = { flood: "Flash flood", storm: "Severe thunderstorm" };
export const SEVERE_GUST_MPH = 58;

export const rise = (g: Gauge, readings = 4): number => {
  const s = g.series.slice(-readings - 1);
  return Math.round((s[s.length - 1].stage - s[0].stage) * 10) / 10;
};

export function attention(state: State): string[] {
  const covered = (h: Hazard) => state.warnings.some((w) => w.hazard === h && w.status === "active");
  const out: string[] = [];
  const high = state.gauges.filter((g) => g.status !== "normal");
  if (high.length && !covered("flood")) {
    const flooding = high.filter((g) => g.status === "flood").length;
    out.push(`River gauges: ${flooding} at flood stage, ${high.length - flooding} at action stage, and no active flash flood warning.`);
  }
  if (state.cell.gust_mph >= SEVERE_GUST_MPH && !covered("storm")) {
    out.push(`Storm cell gusting ${state.cell.gust_mph} mph and no active severe thunderstorm warning.`);
  }
  return out;
}

export interface Chart {
  line: string;
  actionY: number;
  floodY: number;
  min: number;
  max: number;
}

export function chart(g: Gauge, width: number, height: number): Chart {
  const values = [...g.series.map((p) => p.stage), g.action_ft, g.flood_ft];
  const min = Math.floor(Math.min(...values) - 1);
  const max = Math.ceil(Math.max(...values) + 1);
  const y = (v: number) => Math.round((height - ((v - min) / (max - min)) * height) * 10) / 10;
  const dx = width / Math.max(g.series.length - 1, 1);
  return {
    line: g.series.map((p, i) => `${Math.round(i * dx * 10) / 10},${y(p.stage)}`).join(" "),
    actionY: y(g.action_ft),
    floodY: y(g.flood_ft),
    min,
    max,
  };
}
