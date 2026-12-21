export type Metric = "LCP" | "CLS" | "INP" | "TTFB";

export const BUDGET: Record<Metric, { good: number; unit: string }> = {
  LCP: { good: 2500, unit: "ms" },
  CLS: { good: 0.1, unit: "" },
  INP: { good: 200, unit: "ms" },
  TTFB: { good: 800, unit: "ms" },
};

export interface Beacon {
  route: string;
  metric: Metric;
  value: number;
  variant: "baseline" | "regressed";
}

const METRICS = Object.keys(BUDGET) as Metric[];

export function parseBeacon(raw: unknown): Beacon | null {
  if (typeof raw !== "object" || raw === null) return null;
  const b = raw as Record<string, unknown>;
  if (typeof b.route !== "string" || b.route.length > 40) return null;
  if (!METRICS.includes(b.metric as Metric)) return null;
  if (typeof b.value !== "number" || !Number.isFinite(b.value) || b.value < 0) return null;
  if (b.variant !== "baseline" && b.variant !== "regressed") return null;
  return { route: b.route, metric: b.metric as Metric, value: b.value, variant: b.variant };
}

export function p75(values: number[]): number | null {
  if (values.length === 0) return null;
  const s = [...values].sort((a, b) => a - b);
  return s[Math.ceil(0.75 * s.length) - 1];
}

export interface Row {
  route: string;
  variant: string;
  metric: Metric;
  samples: number;
  p75: number;
  status: "pass" | "fail";
}

export class Store {
  private beacons: Beacon[] = [];
  add(b: Beacon) {
    this.beacons.push(b);
    if (this.beacons.length > 2000) this.beacons.shift();
  }
  reset() {
    this.beacons = [];
  }
  summary(): Row[] {
    const groups = new Map<string, Beacon[]>();
    for (const b of this.beacons) {
      const k = `${b.route}|${b.variant}|${b.metric}`;
      groups.set(k, [...(groups.get(k) ?? []), b]);
    }
    return [...groups.entries()].map(([k, list]) => {
      const [route, variant, metric] = k.split("|");
      const v = p75(list.map((x) => x.value)) ?? 0;
      return {
        route,
        variant,
        metric: metric as Metric,
        samples: list.length,
        p75: v,
        status: v <= BUDGET[metric as Metric].good ? "pass" : "fail",
      };
    });
  }
}
