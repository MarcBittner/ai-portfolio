import type { Evaluation, Option, Step } from "./types";

export const HOLD = "hold";
export type Picks = Record<string, string>;

export const clock = (slot: number) => {
  const m = 300 + slot * 15;
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
};

export const money = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;

export const chosen = (e: Evaluation | undefined, id: string): Option | undefined => e?.options.find((o) => o.id === id);

export const STATUS = {
  go: { text: "Fits", mark: "✓" },
  fragile: { text: "Breaks on a bad day", mark: "!" },
  no: { text: "Does not fit", mark: "✕" },
} as const;

/** The totals under the reader's own picks; a held store keeps its rate of today. */
export function totals(stores: string[], evals: Record<string, Evaluation>, picks: Picks) {
  let net = 0, hours = 0, live = 0, orders = 0, before = 0, after = 0, failing = 0;
  for (const name of stores) {
    const e = evals[name];
    if (!e) continue;
    const base = e.options[0].value;
    const o = chosen(e, picks[name]);
    orders += base.orders;
    before += base.orders * base.short_before;
    after += base.orders * (o?.passes ? o.value.short_after : base.short_before);
    if (!o) continue;
    live++;
    if (!o.passes) {
      failing++;
      continue;
    }
    net += o.value.net;
    hours += o.extra_hours;
  }
  const rate = (x: number) => (orders ? x / orders : 0);
  return { net, hours, live, failing, before: rate(before), after: rate(after) };
}

/** What a store misses when the routine is sent out unchanged. */
export function breaks(e: Evaluation): string {
  const normal = [...new Set(e.days.flatMap((d) => d.breaks_at))];
  if (normal.length) return `Skips: ${normal.join(", ")}`;
  if (e.bad.length) return `If ${e.bad[0].text}: ${e.bad[0].breaks_at.join(", ")}`;
  return "Nothing";
}

export type Group = "count" | "orders" | "fill" | "delivery" | "other" | "break";
export const GROUPS: { id: Group; label: string }[] = [
  { id: "count", label: "Count" },
  { id: "orders", label: "Online orders" },
  { id: "fill", label: "Fill the floor" },
  { id: "delivery", label: "Delivery" },
  { id: "other", label: "Open, close, checks" },
  { id: "break", label: "Break" },
];

export function groupOf(id: string, steps: Step[]): Group {
  if (id === "break" || id === "count") return id;
  const driver = steps.find((s) => s.id === id)?.driver;
  return driver === "orders" ? "orders" : driver === "sold" ? "fill" : driver === "cartons" ? "delivery" : "other";
}

const SHORT: Record<string, string> = {
  count: "Count", fill_am: "Fill", fill_pm: "Fill", pick_am: "Orders 1", pick_pm: "Orders 2", receive: "Truck",
  book_in: "Scan in", high_theft: "Tags", open_up: "Open", close_down: "Close", break: "Break",
};
/** A bar label only where it fits: a slot is about 14 px, a letter about 7. */
export function barLabel(id: string, name: string, slots: number): string {
  const text = SHORT[id] ?? name;
  return text.length * 7 <= slots * 14 - 6 ? text : "";
}

export function range(people: { start: number; end: number }[], close: number): [number, number] {
  const from = Math.min(...people.map((p) => p.start));
  const to = Math.max(close + 4, ...people.map((p) => p.end));
  return [Math.floor(from / 4) * 4, Math.ceil(to / 4) * 4];
}

export function newStep(steps: Step[]): Step {
  let n = 1;
  while (steps.some((s) => s.id === `own_${n}`)) n++;
  return {
    id: `own_${n}`, name: "Window and visual change", driver: "fixed", share: 1, fixed_minutes: 60, minutes_per_unit: 0,
    carries: false, who: "associate", handheld: false, crew_min: 1, crew_max: 2,
    start_from: { anchor: "open", minutes: -120 }, finish_by: { anchor: "open", minutes: 0 },
    after: [], needs: [], days: "every", protected: false, keep: 5,
  };
}
