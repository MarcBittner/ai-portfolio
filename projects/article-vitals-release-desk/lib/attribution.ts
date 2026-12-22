import { BUDGET, METRICS, Metric, PageType, RELEASES, Release, Sample, START_MINUTE, NOW_MINUTE } from "./traffic";

export function p75(values: number[]): number {
  if (!values.length) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.ceil(sorted.length * 0.75) - 1];
}

export function vitals(all: Sample[], pages: PageType[], from: number, to: number): Record<Metric, number> {
  const rows = all.filter((s) => pages.includes(s.page) && s.minute >= from && s.minute < to);
  return { lcp: p75(rows.map((s) => s.lcp)), inp: p75(rows.map((s) => s.inp)), cls: p75(rows.map((s) => s.cls)) };
}

export type Impact = { release: Release; change: Record<Metric, number>; cause: Metric[] };

// Change on the pages a release touched, minus the change on the pages it did not, over the same minutes.
export function impacts(all: Sample[], pageTypes: PageType[] = ["Article", "Home", "Section", "Video"]): Impact[] {
  return RELEASES.map((release, i) => {
    const before = i === 0 ? START_MINUTE : RELEASES[i - 1].minute;
    const after = i + 1 < RELEASES.length ? RELEASES[i + 1].minute : NOW_MINUTE;
    const other = pageTypes.filter((p) => !release.pages.includes(p));
    const delta = (pages: PageType[], m: Metric) => {
      const changes = pages.map((p) => vitals(all, [p], release.minute, after)[m] - vitals(all, [p], before, release.minute)[m]);
      return changes.reduce((a, b) => a + b, 0) / (changes.length || 1);
    };
    const change = { lcp: 0, inp: 0, cls: 0 };
    for (const m of METRICS) change[m] = delta(release.pages, m) - delta(other, m);
    // A quarter of the budget is well above the sample noise.
    const cause = METRICS.filter((m) => change[m] > BUDGET[m] * 0.25);
    return { release, change, cause };
  });
}

export function format(metric: Metric, value: number): string {
  if (metric === "lcp") return `${(value / 1000).toFixed(2)} s`;
  if (metric === "inp") return `${Math.round(value)} ms`;
  return value.toFixed(3);
}

export function signed(metric: Metric, value: number): string {
  const text = format(metric, Math.abs(value));
  return `${value < 0 ? "-" : "+"}${text}`;
}
