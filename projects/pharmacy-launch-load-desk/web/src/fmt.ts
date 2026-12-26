import type { View } from "./types";

export const num = (n: number) => n.toLocaleString("en-US");
export const usd = (n: number) => (n < 0 ? "-$" : "$") + Math.abs(n).toLocaleString("en-US");
export const count = (n: number, one: string, many = one + "s") => `${num(n)} ${n === 1 ? one : many}`;

/** Each launch, late total and money figure that differs between two views of the plan, in words. */
export function changes(before: View, after: View): string[] {
  const out: string[] = [];
  for (const a of after.launches) {
    const b = before.launches.find((x) => x.id === a.id);
    if (!b) out.push(`${a.name} is new in the list.`);
    else if (b.state !== a.state) out.push(`${a.name}: ${b.state} → ${a.state}.`);
  }
  for (const b of before.launches) if (!after.launches.some((x) => x.id === b.id)) out.push(`${b.name} left the list.`);
  for (const w of after.work) {
    const b = before.work.find((x) => x.id === w.id);
    if (b && b.missed_weeks !== w.missed_weeks) out.push(`Weeks past a legal date: ${b.missed_weeks} → ${w.missed_weeks}.`);
  }
  if (before.late !== after.late) out.push(`Late prescriptions: ${num(before.late)} → ${num(after.late)}.`);
  if (before.net !== after.net) out.push(`Earned over 26 weeks: ${usd(before.net)} → ${usd(after.net)}.`);
  return out;
}

export type Band = "ok" | "tight" | "over";
export const band = (load: number, reserve: number): Band =>
  load > 1 + 1e-9 ? "over" : load > 1 - reserve / 100 + 1e-9 ? "tight" : "ok";
