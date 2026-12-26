import { LOTS, OFFERS, RULES, type Offer } from "./data";
import { counterFee, decide, type Decision, type HouseRules, type Lot, type Terms } from "./engine";

export interface Desk {
  offers: Offer[];
  counters: Record<string, Terms>;
  lots: Lot[];
  rules: HouseRules;
  selected: string;
}

const KEY = "license-desk-1";
type Store = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export const sample = (): Desk => structuredClone({ offers: OFFERS, counters: {}, lots: LOTS, rules: RULES, selected: OFFERS[0].id });

/** What each offer comes to. An exclusive deal is charged with what the other offers would have left. */
export function worthOf(desk: Pick<Desk, "offers" | "lots" | "rules">): Record<string, Decision> {
  const alone = desk.offers.map((o) => {
    const d = decide({ ...o.asked, exclusive: false }, desk.lots, desk.rules, o.deadlineWeeks);
    const net = d.verdict === "decline" ? 0 : d.verdict === "sign" ? d.offer.net : d.counter!.result.net;
    return { id: o.id, net };
  });
  return Object.fromEntries(desk.offers.map((o) => [
    o.id, decide(o.asked, desk.lots, desk.rules, o.deadlineWeeks, othersNet(alone, o.id)),
  ]));
}

const othersNet = (alone: { id: string; net: number }[], id: string) => alone.reduce((s, x) => (x.id === id ? s : s + x.net), 0);

export const repriced = (asked: Terms, counter: Terms, lots: Lot[], rules: HouseRules): Terms => ({
  ...counter, fee: counterFee(asked, counter, lots, rules),
});

export function load(store: Store): Desk {
  try {
    const desk = JSON.parse(store.getItem(KEY) ?? "null") as Desk | null;
    if (!desk?.offers.length || !desk.lots.length || !desk.counters) return sample();
    for (const d of Object.values(worthOf(desk))) if (!Number.isFinite(d.offer.net)) return sample();
    if (!desk.offers.some((o) => o.id === desk.selected)) desk.selected = desk.offers[0].id;
    return desk;
  } catch {
    return sample();
  }
}

export function save(desk: Desk, store: Store): void {
  try {
    store.setItem(KEY, JSON.stringify(desk));
  } catch {
    // A full or blocked store only means that a reload starts from the sample again.
  }
}
