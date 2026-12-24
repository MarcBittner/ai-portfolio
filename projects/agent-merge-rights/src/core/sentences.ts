import type { Change } from "../engine/types.ts";

const UNITS: [RegExp, (n: number) => string][] = [
  [/_MS$/, (n) => (n >= 120_000 && n % 60_000 === 0 ? `${n / 60_000} min` : n >= 1_000 ? `${n / 1_000} s` : `${n} ms`)],
  [/_SECONDS$/, (n) => `${n} s`],
  [/_MINUTES$/, (n) => `${n} min`],
  [/_DAYS$/, (n) => `${n} days`],
  [/_PERCENT$/, (n) => `${n} %`],
  [/_CENTS$/, (n) => `${(n / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}`],
];

type Told = Pick<Change, "kind" | "place" | "before" | "after" | "constant">;

const short = (text: string) => {
  const flat = text.replace(/\s+/g, " ");
  return flat.length > 70 ? `${flat.slice(0, 67)}...` : flat;
};

export function tell(change: Told): string {
  const { kind, place, before, after, constant } = change;
  if (kind === "constant" && constant) {
    const [unit, show] = UNITS.find(([suffix]) => suffix.test(constant)) ?? [/$/, (n: number) => n.toLocaleString("en-US")];
    const name = constant.replace(unit, "").replaceAll("_", " ").toLowerCase();
    const [from, to] = [before, after].map((text) => Number(text.replaceAll("_", ""))) as [number, number];
    const changed = constant.endsWith("_MS") && to === from + 1 ? "1 ms more" : show(to);
    return `${name.charAt(0).toUpperCase()}${name.slice(1)} ${show(from)} to ${changed}`;
  }
  if (kind === "removed call") return `${short(before)} is left out in ${place}`;
  if (kind === "early return") return `${place} returns at once and does nothing`;
  return `${short(before)} becomes ${short(after)} in ${place}`;
}

export const sentence = (change: Told & { result: string }): string => `${tell(change)}: ${{ "not reached": "no test even runs it", "skipped by a comment": "a comment tells Stryker to skip it" }[change.result] ?? "no test fails"}.`;

/** Which change to show first. A fixed order by kind, no score: a wrong time or a missing action hurts a caller most. */
export function badness(change: Told): number {
  const tenfold = change.kind === "constant" && Number(change.after.replaceAll("_", "")) === 10 * Number(change.before.replaceAll("_", ""));
  if (tenfold && change.constant && /_(MS|SECONDS|MINUTES|DAYS)$/.test(change.constant)) return 9;
  if (change.kind === "removed call") return 8;
  if (tenfold && change.constant) return 7;
  if (change.kind === "constant") return tenfold ? 2 : 0;
  return { "early return": 6, comparison: 5, "state name": 4, boolean: 4, arithmetic: 3, boundary: 1, other: 0 }[change.kind];
}
