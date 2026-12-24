import type { Range, Review, Run, Trial, Verdict } from "./api";

export const pct = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;
/** A change with its sign. A true minus sign, and no "-0". */
export const change = (x: number, digits = 1) => {
  const n = Number((x * 100).toFixed(digits));
  return `${n > 0 ? "+" : n < 0 ? "−" : ""}${Math.abs(n).toFixed(digits)}%`;
};
export const span = (r: Range) => `${change(r.low)} to ${change(r.high)}`;
export const whole = (n: number) => Math.round(n).toLocaleString("en-US");

export const ANSWER: Record<Verdict["answer"], { mark: string; label: string }> = {
  test: { mark: "✓", label: "Ready to test" },
  stop: { mark: "✕", label: "Do not test" },
  wait: { mark: "…", label: "Log too thin" },
};

export function highest(rows: { key: string; value: number }[]): string {
  return rows.reduce((a, b) => (b.value > a.value ? b : a)).key;
}

export function winners(r: Review) {
  const of = (f: (x: { logged: Range; corrected: Range }) => number) =>
    highest([{ key: "production", value: f(r.production) }, ...r.runs.map((x) => ({ key: x.key, value: f(x) }))]);
  return { logged: of((x) => x.logged.value), corrected: of((x) => x.corrected.value) };
}

const nameOf = (r: Review, key: string) => r.runs.find((x) => x.key === key)?.name ?? "production";

export function headline(r: Review): { title: string; why: string } {
  const w = winners(r);
  const pick = r.runs.find((x) => x.key === r.pick);
  const others = `Logged recall ranks ${nameOf(r, w.logged)} first. Corrected recall ranks ${nameOf(r, w.corrected)} first${
    w.corrected !== "production" && w.corrected !== r.pick
      ? `, but replayed on the log that run changes saves per session by ${change(r.runs.find((x) => x.key === w.corrected)!.lift.value)}` : ""}.`;
  if (!pick) return { title: "Leave the A/B slot empty", why: `No run passes both limits below. ${others}` };
  return {
    title: `Give the A/B slot to ${pick.name}`,
    why: `Replayed on the log, it changes saves per session by ${change(pick.lift.value)} (${span(pick.lift)}). ${others}`,
  };
}

export function reason(v: Verdict, lift: Range | null, days: number, smallest: number, harm: number): string {
  if (!lift) return "The log holds no save that production's slots explain, so there is nothing to compare.";
  if (v.answer === "stop") return `Even the top of the range, ${change(lift.high)}, is below the smallest lift worth shipping (${change(smallest)}).`;
  if (v.answer === "test") return `The likely lift, ${change(lift.value)}, is worth shipping, and the bottom of the range, ${change(lift.low)}, stays above the loss you accept (${change(-harm)}).`;
  const open = lift.value >= smallest
    ? `The likely lift is ${change(lift.value)}, but it may also cost ${change(lift.low)}, more than the loss you accept (${change(-harm)}).`
    : `The likely lift, ${change(lift.value)}, is below ${change(smallest)}, but the range still reaches ${change(lift.high)}.`;
  return `${open} ${v.days_needed ? `About ${v.days_needed} days of log would settle it, you have ${days}.` : "More days of the same log would not settle it within a year. Raise the share of even traffic."}`;
}

export function swapText(run: Run, slots: number): string {
  const better = run.put_in >= run.taken_out;
  return `${run.name} changes ${run.swapped.toFixed(1)} of the ${slots} slots. The pins it takes out get ${run.taken_out.toFixed(1)} saves per 100 times shown, the pins it puts in get ${run.put_in.toFixed(1)}. ${
    better ? "The swap pays." : "It finds more of what people would save somewhere, but not the pins they save most often."}`;
}

export function trialText(t: Trial, replay: Range): string {
  const agree = Math.sign(t.lift.value) === Math.sign(replay.value);
  const settled = t.lift.low > 0 ? "a gain" : t.lift.high < 0 ? "a loss" : "no clear change";
  return `The test shows ${settled}. The replay said ${change(replay.value)}${agree ? ", the same direction." : ", the other direction."}`;
}

/** Position on a scale that is the same for every row. */
export function scale(ranges: Range[], extra: number[]) {
  const all = [...ranges.flatMap((r) => [r.low, r.high]), ...extra, 0];
  const low = Math.min(...all), high = Math.max(...all), pad = (high - low) * 0.05 || 0.1;
  return (x: number) => ((x - low + pad) / (high - low + 2 * pad)) * 100;
}
