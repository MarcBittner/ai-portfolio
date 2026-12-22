import type { Quote, Slot } from "./types.js";

export type Rules = { floor: number; ceiling: number; now: string; skipHeld: boolean; keepPromos: boolean };

const sameTimeLastWeeks = (a: string, b: string) =>
  a.slice(11) === b.slice(11) && new Date(a.slice(0, 10) + "T00:00Z").getUTCDay() === new Date(b.slice(0, 10) + "T00:00Z").getUTCDay();

/** Prices unsold future slots from how full the same weekday and time ran before. A price moves at most 20% per run. */
export function quote(slots: Slot[], rules: Rules): Quote[] {
  const past = slots.filter((s) => s.starts < rules.now && s.capacity > 0);
  const out: Quote[] = [];
  for (const s of slots) {
    if (s.starts < rules.now || s.sold >= s.capacity) continue;
    if ((s.held && rules.skipHeld) || (s.promo && rules.keepPromos)) continue;
    const history = past.filter((p) => sameTimeLastWeeks(p.starts, s.starts));
    if (!history.length) continue;
    const fill = history.reduce((sum, p) => sum + p.sold / p.capacity, 0) / history.length;
    const factor = 1 + Math.max(-0.2, Math.min(0.2, (fill - 0.6) * 0.5));
    const price = Math.min(rules.ceiling, Math.max(rules.floor, Math.round(s.price * factor)));
    const why = `usually ${Math.round(fill * 100)}% sold`;
    out.push({ id: s.id, starts: s.starts, open: s.capacity - s.sold, was: s.price, price, why });
  }
  return out.sort((a, b) => a.starts.localeCompare(b.starts));
}
