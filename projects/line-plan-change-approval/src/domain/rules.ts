import { CHEAP, GROUPS, MONTHS, PRICE_STEPS, SMALLEST_ORDER, fabricByName, type Field, type Item } from "./data";

export interface Change { itemId: number; field: Field; to: number | string }
export interface Proposal extends Change { id: number; from: number | string; reason: string }
export interface Verdict { state: "ok" | "with" | "blocked"; with: number[]; why?: string }
export interface Figures {
  sales: number;
  cost: number;
  markup: number;
  plainAverage: number;
  underCheap: number;
  groupsWithoutCheap: string[];
  short: { fabric: string; yards: number }[];
}

export const costOf = (i: Item) => Math.round((i.make + i.yards * fabricByName(i.fabric)!.perYard) * 100) / 100;

export function yardsByFabric(items: Item[]): Map<string, number> {
  const yards = new Map<string, number>();
  for (const i of items) yards.set(i.fabric, Math.round((yards.get(i.fabric) ?? 0) + i.yards * i.pieces));
  return yards;
}

export function figures(items: Item[]): Figures {
  const sales = items.reduce((n, i) => n + i.price * i.pieces, 0);
  const cost = items.reduce((n, i) => n + costOf(i) * i.pieces, 0);
  return {
    sales,
    cost: Math.round(cost),
    markup: (sales - cost) / sales,
    plainAverage: items.reduce((n, i) => n + (i.price - costOf(i)) / i.price, 0) / items.length,
    underCheap: items.filter((i) => i.price < CHEAP).length,
    groupsWithoutCheap: GROUPS.filter((g) => !items.some((i) => i.group === g && i.price < CHEAP)),
    short: [...yardsByFabric(items)]
      .filter(([, y]) => y < SMALLEST_ORDER)
      .map(([fabric, yards]) => ({ fabric, yards })),
  };
}

const yd = (n: number) => n.toLocaleString("en-US");

// What `after` breaks that `before` did not; a shortfall that grows counts as new.
export function newProblems(before: Item[], after: Item[]): string[] {
  const a = figures(before), b = figures(after);
  const short = b.short
    .filter((s) => !a.short.some((o) => o.fabric === s.fabric && o.yards <= s.yards))
    .map((s) => `The ${s.fabric} would have orders of ${yd(s.yards)} yards, under the mill's smallest order of ${yd(SMALLEST_ORDER)}.`);
  const cheap = b.groupsWithoutCheap
    .filter((g) => !a.groupsWithoutCheap.includes(g))
    .map((g) => `No item in ${g} would be under $${CHEAP}.`);
  return [...short, ...cheap];
}

const arrivesLate = (item: Item) => {
  const fabric = fabricByName(item.fabric)!;
  return fabric.arrives <= item.month ? null
    : `The ${fabric.name} arrives in ${MONTHS[fabric.arrives]}, after item ${item.id}'s ${MONTHS[item.month]} delivery.`;
};

// The limits that do not depend on the other items.
function checkValue(items: Item[], c: Change): string | null {
  const item = items.find((i) => i.id === c.itemId);
  if (!item) return `There is no item ${c.itemId}.`;
  if (item.locked) return `Item ${item.id} is already ordered from the factory, so it cannot change.`;
  if (c.field === "price") {
    if (!PRICE_STEPS.includes(c.to as number)) return `$${c.to} is not one of the brand's price steps.`;
  } else if (c.field === "fabric") {
    const fabric = fabricByName(String(c.to));
    if (!fabric) return `"${c.to}" is not in the fabric library.`;
    if (!fabric.groups.includes(item.group)) return `The ${fabric.name} is not used for ${item.group}.`;
  } else if (c.field === "month") {
    if (![1, 2, 3, 4].includes(c.to as number)) return "Delivery is January, February, March or April.";
  } else return "Only price, fabric and delivery month can change.";
  return item[c.field] === c.to ? `Item ${item.id} already has that ${c.field}.` : null;
}

export const sameValues = (a: Item[], b: Item[]) =>
  JSON.stringify(a.map((i) => ({ ...i, version: 0 }))) === JSON.stringify(b.map((i) => ({ ...i, version: 0 })));

export function applyChange(items: Item[], c: Change): Item[] {
  return items.map((i) => (i.id === c.itemId ? { ...i, [c.field]: c.to, version: i.version + 1 } : i));
}

export function checkChange(items: Item[], c: Change): string | null {
  return checkValue(items, c) ?? arrivesLate(applyChange(items, c)[c.itemId - 1]);
}

// A proposal no longer holds if the item it was made for has moved on.
function stale(items: Item[], p: Proposal): string | null {
  const item = items.find((i) => i.id === p.itemId);
  if (item && !item.locked && item[p.field] !== p.from) {
    return `Item ${p.itemId}'s ${p.field === "month" ? "delivery month" : p.field} has changed since this was proposed.`;
  }
  return checkValue(items, p);
}

function trouble(items: Item[], set: Proposal[]): string | null {
  const after = set.reduce(applyChange, items);
  for (const p of set) {
    const late = arrivesLate(after[p.itemId - 1]);
    if (late) return late;
  }
  return newProblems(items, after)[0] ?? null;
}

function* choose<T>(list: T[], k: number): Generator<T[]> {
  if (k === 0) { yield []; return; }
  for (let i = 0; i <= list.length - k; i++) {
    for (const rest of choose(list.slice(i + 1), k - 1)) yield [list[i], ...rest];
  }
}

// Worked out from the plan as it stands, never stored: the smallest set of waiting changes p needs beside it.
export function verdict(items: Item[], p: Proposal, others: Proposal[]): Verdict {
  const gone = stale(items, p);
  if (gone) return { state: "blocked", with: [], why: gone };
  const alone = trouble(items, [p]);
  if (!alone) return { state: "ok", with: [] };
  const live = others.filter((o) => o.id !== p.id && !stale(items, o));
  for (let k = 1; k <= live.length; k++) {
    for (const more of choose(live, k)) {
      if (!trouble(items, [p, ...more])) return { state: "with", with: more.map((o) => o.id) };
    }
  }
  return { state: "blocked", with: [], why: alone };
}
