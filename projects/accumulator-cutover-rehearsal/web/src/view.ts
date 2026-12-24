import type { Day, Pair, Plan, Report, TraceLine } from "./types";

export const DAYS = 28;
export type State = { plan: Plan | null; claims: string | null; undo: Plan[] };
export const FRESH: State = { plan: null, claims: null, undo: [] };

export const TABS = ["What goes wrong", "Members", "Runbook", "Your own claims"] as const;
export type Tab = (typeof TABS)[number];
export const slug = (t: Tab) => t.toLowerCase().replaceAll(" ", "-");
export const tabOf = (hash: string): Tab => TABS.find((t) => `#${slug(t)}` === hash) ?? TABS[0];

export const num = (v: number) => v.toLocaleString("en-US");
export const usd = (cents: number) =>
  `${cents < 0 ? "-" : ""}$${(Math.abs(cents) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
export const pair = ([d, o]: Pair) => `${usd(d)} / ${usd(o)}`;
export const some = (n: number, one: string) => `${num(n)} ${one}${n === 1 ? "" : "s"}`;

export function changed(s: State, from: Plan, part: Partial<Plan>): State {
  return { ...s, plan: { ...from, ...part }, undo: [...s.undo, from].slice(-20) };
}

export type Bar = { from: number; to: number; text: string; tone: "old" | "new" | "part" | "plain" };
/** The lanes over the calendar. `to` is the last day that is covered. */
export function lanes(r: Pick<Report, "plan" | "ready">): { name: string; bars: Bar[] }[] {
  const p = r.plan;
  const bar = (from: number, to: number, text: string, tone: Bar["tone"]): Bar[] => (to >= from ? [{ from, to, text, tone }] : []);
  const end = p.back ? p.back - 1 : DAYS;
  return [
    { name: "Old service gets claims", bars: bar(1, p.stop ? p.stop - 1 : DAYS, "", "old") },
    { name: "New service gets claims", bars: bar(p.dual, DAYS, "", "new") },
    { name: "History is copied", bars: bar(p.copy, r.ready === null ? DAYS : Math.max(p.copy, r.ready), "", "plain") },
    { name: "Both are compared", bars: r.ready === null ? [] : bar(Math.max(r.ready, p.dual), p.first - 1, "", "plain") },
    { name: "Members are answered by", bars: [
      ...bar(1, p.first - 1, "old", "old"), ...bar(p.first, Math.min(p.all - 1, end), `${p.share}%`, "part"), ...bar(p.all, end, "new", "new"),
      ...(p.back ? bar(p.back, DAYS, "old", "old") : [])] },
  ];
}

export const tallest = (days: Day[]) => Math.max(1, ...days.map((d) => d.move + d.old));

/** Where the two services first part from the claims, so the reader need not hunt for it. */
export function partings(lines: TraceLine[], begin: { old: Pair; right: Pair }): { old: number | null; new: number | null } {
  const same = (a: Pair, b: Pair) => a[0] === b[0] && a[1] === b[1];
  const asked = lines.findIndex((l) => l.wrong === "new");
  return {
    old: same(begin.old, begin.right) ? orNull(lines.findIndex((l) => !same(l.old, l.right))) : -1,
    new: orNull(asked),
  };
}
const orNull = (i: number) => (i < 0 ? null : i);

/** The same question with the same answers in a row is one line that counts. */
export function folded(lines: TraceLine[]): (TraceLine & { times: number; until: string })[] {
  const out: (TraceLine & { times: number; until: string })[] = [];
  const key = (l: TraceLine) => JSON.stringify([l.wrong, l.old, l.new, l.right]);
  for (const l of lines) {
    const last = out[out.length - 1];
    if (last && l.kind === "lookup" && last.kind === "lookup" && key(last) === key(l)) {
      last.times++;
      last.until = l.when;
    } else out.push({ ...l, times: 1, until: l.when });
  }
  return out;
}

export function toCsv(changes: Report["changes"]): string {
  const money = (c: number) => (c / 100).toFixed(2);
  return ["member,old_deductible_left,new_deductible_left,old_out_of_pocket_left,new_out_of_pocket_left",
    ...changes.map((c) => [c.member, money(c.old[0]), money(c.new[0]), money(c.old[1]), money(c.new[1])].join(","))].join("\n");
}

const KEY = "accumulator-cutover";
export function load(): State {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s && typeof s === "object" ? { ...FRESH, ...s, undo: Array.isArray(s.undo) ? s.undo : [] } : FRESH;
  } catch {
    return FRESH;
  }
}
export function save(s: State) {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    /* a full or blocked store only means the plan is gone after a reload */
  }
}
