import type { Item, Plan, Result, State } from "./types";

export const SAY: Record<State, string> = {
  clean: "Ready", confirm: "Confirm the key", rekey: "Change the key", edit: "Edit the item", rewrite: "Back to the writer", new: "Write a new item",
};

export function time(minutes: number): string {
  const h = Math.floor(minutes / 60), m = Math.round(minutes % 60);
  return [h ? `${h} h` : "", m || !h ? `${m} min` : ""].filter(Boolean).join(" ");
}

export function headline(p: Plan): string {
  if (p.work.length === 0) return `The form is full: ${p.size} of ${p.size} places have an item you can defend.`;
  const start = `${p.ready} of ${p.size} places have an item you can defend.`;
  return `${start} The work on the rest ${p.reachable ? "fits" : "does not fit"} into your time.`;
}

/** The item to open first: one with two defensible answers, else the first job, else the first item. */
export function firstItem(r: Result): string {
  const two = r.items.find((i) => i.findings.some((f) => f.code === "two") && r.plan.picked.includes(i.id));
  return two?.id ?? r.plan.work.find((w) => w.id)?.id ?? r.items[0]?.id ?? "";
}

/** The button that says where to begin. */
export function begin(r: Result): { id: string; say: string } {
  const id = firstItem(r), i = r.items.find((x) => x.id === id);
  if (!i || r.plan.work.length === 0) return { id: "", say: "" };
  return { id, say: i.findings.some((f) => f.code === "two") ? `Start with ${id}: two answers can be defended` : `Start with ${id}: ${SAY[i.state].toLowerCase()}` };
}

export function nextJob(p: Plan, not: string): string {
  return p.work.find((w) => w.id && w.id !== not)?.id ?? "";
}

/** Puts an item's new text where the old one stands in the batch. */
export function swapItem(batch: Item[], id: string, text: string): string {
  return batch.map((i) => (i.id === id ? text.trim() : i.text)).join("\n\n") + "\n";
}

export function guess(keys: Record<string, number>): string {
  const all = Object.values(keys).reduce((a, b) => a + b, 0);
  const [letter, n] = Object.entries(keys).sort((a, b) => b[1] - a[1])[0] ?? ["A", 0];
  return `${Object.entries(keys).map(([k, v]) => `${k} ${v}`).join(", ")}. A candidate who marks ${letter} all the way scores ${n} of ${all}.`;
}

export const value = (v: number | number[] | null): string =>
  v === null ? "not found" : (Array.isArray(v) ? v : [v]).map((x) => String(Number(x.toPrecision(8)))).join(", ");
