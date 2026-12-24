import type { Answer, Cart, Code, Combines, DiscountClass, Line, OrderCandidate, ProductCandidate, Settings } from "./types";

/** Decimal money to whole cents, halves away from zero, from the digits and not from a float product. */
export function toCents(amount: string | number): number {
  const n = Number(amount);
  return Math.sign(n) * Math.round(Number(`${Math.abs(n).toFixed(6)}e2`));
}
const part = (cents: number, percentage: number) => Math.round((cents * percentage) / 100 + 1e-9);

export const isBag = (l: Line) => l.merchandise.__typename === "ProductVariant" && l.merchandise.product.hasAnyTag;
export const unit = (l: Line) => toCents(l.cost.amountPerQuantity.amount);
export const lineTotal = (l: Line) => unit(l) * l.quantity;
const listUnit = (l: Line) => toCents(l.cost.compareAtAmountPerQuantity?.amount ?? l.cost.amountPerQuantity.amount);

interface Discount {
  name: string;
  title: string;
  classes: DiscountClass[];
  combinesWith: Combines;
  perLine: Map<string, number>;
  order: (subtotals: Map<string, number>) => number;
}
export interface Priced { list: number; before: number; paid: number; contribution: number; applied: string[]; steps: { label: string; amount: number }[] }

function lineSavings(cart: Cart, c: ProductCandidate): Map<string, number> {
  const out = new Map<string, number>();
  let left = c.value.fixedAmount ? toCents(c.value.fixedAmount.amount) : 0;
  for (const t of c.targets) {
    const line = cart.lines.find((l) => l.id === t.cartLine.id)!;
    const items = Math.min(line.quantity, t.cartLine.quantity ?? line.quantity);
    const base = unit(line) * items;
    let saving: number;
    if (c.value.percentage) saving = part(base, c.value.percentage.value);
    else if (c.value.fixedAmount!.appliesToEachItem) saving = Math.min(base, toCents(c.value.fixedAmount!.amount) * items);
    else {
      saving = Math.min(base, left);
      left -= saving;
    }
    out.set(line.id, Math.max(out.get(line.id) ?? 0, saving));
  }
  return out;
}
const sum = (m: Iterable<number>) => [...m].reduce((a, b) => a + b, 0);

function orderSaving(c: OrderCandidate, subtotals: Map<string, number>): number {
  const excluded = new Set(c.targets.flatMap((t) => t.orderSubtotal.excludedCartLineIds));
  const base = sum([...subtotals].filter(([id]) => !excluded.has(id)).map(([, v]) => v));
  return c.value.percentage ? part(base, c.value.percentage.value) : Math.min(base, toCents(c.value.fixedAmount!.amount));
}

function fromFunction(cart: Cart, answer: Answer, combinesWith: Combines): Discount | null {
  if (!answer.ok) return null;
  const perLine = new Map<string, number>();
  const orders: { candidates: OrderCandidate[]; first: boolean }[] = [];
  const classes = new Set<DiscountClass>();
  for (const op of answer.operations) {
    if ("productDiscountsAdd" in op) {
      const { candidates, selectionStrategy } = op.productDiscountsAdd;
      if (!candidates.length) continue;
      const each = candidates.map((c) => lineSavings(cart, c));
      const used = selectionStrategy === "ALL" ? each : selectionStrategy === "FIRST" ? each.slice(0, 1) : [each.reduce((a, b) => (sum(b.values()) > sum(a.values()) ? b : a))];
      for (const m of used) for (const [id, v] of m) perLine.set(id, Math.max(perLine.get(id) ?? 0, v));
      classes.add("PRODUCT");
    } else if (op.orderDiscountsAdd.candidates.length) {
      orders.push({ candidates: op.orderDiscountsAdd.candidates, first: op.orderDiscountsAdd.selectionStrategy === "FIRST" });
      classes.add("ORDER");
    }
  }
  if (!classes.size) return null;
  return {
    name: "launch", title: "Launch offer", classes: [...classes], combinesWith, perLine,
    order: (s) => Math.max(0, ...orders.map((o) => (o.first ? orderSaving(o.candidates[0], s) : Math.max(...o.candidates.map((c) => orderSaving(c, s)))))),
  };
}

function fromCode(cart: Cart, codes: Code[]): Discount | null {
  const c = codes.find((x) => x.code === cart.code);
  if (!c) return null;
  const perLine = new Map<string, number>();
  if (c.class === "PRODUCT") {
    for (const l of cart.lines) {
      if (c.onlyVariant && !(l.merchandise.__typename === "ProductVariant" && l.merchandise.id === c.onlyVariant)) continue;
      perLine.set(l.id, c.percentage ? part(lineTotal(l), c.percentage) : Math.min(lineTotal(l), toCents(c.fixedPerItem ?? 0) * l.quantity));
    }
  }
  return {
    name: c.code, title: `Code ${c.code}`, classes: [c.class], combinesWith: c.combinesWith, perLine,
    order: (s) => (c.class === "ORDER" ? part(sum(s.values()), c.percentage ?? 0) : 0),
  };
}

const allows = (a: Discount, b: Discount) => b.classes.every((c) => (c === "PRODUCT" ? a.combinesWith.productDiscounts : a.combinesWith.orderDiscounts));

/**
 * What the customer pays. Two discounts stack only when each allows the other's class, otherwise the better one wins.
 * A line takes one product discount, the larger. Order discounts work on what product discounts leave.
 */
export function price(cart: Cart, answer: Answer | null, codes: Code[], s: Settings): Priced {
  const launch = answer && fromFunction(cart, answer, s.combinesWith);
  const code = fromCode(cart, codes);
  const options: Discount[][] = [[]];
  if (launch) options.push([launch]);
  if (code) options.push([code]);
  if (launch && code && allows(launch, code) && allows(code, launch)) options.push([launch, code]);

  const before = sum(cart.lines.map(lineTotal));
  const list = sum(cart.lines.map((l) => Math.max(listUnit(l) * l.quantity, lineTotal(l))));
  let best = { saved: 0, applied: [] as string[], steps: [] as Priced["steps"] };
  for (const set of options) {
    const saved = new Map<Discount, number>(set.map((d) => [d, 0]));
    const subtotals = new Map<string, number>();
    for (const l of cart.lines) {
      const winner = set.reduce<Discount | null>((a, d) => ((d.perLine.get(l.id) ?? 0) > (a?.perLine.get(l.id) ?? 0) ? d : a), null);
      const saving = winner?.perLine.get(l.id) ?? 0;
      if (winner) saved.set(winner, saved.get(winner)! + saving);
      subtotals.set(l.id, lineTotal(l) - saving);
    }
    let left = sum(subtotals.values());
    for (const d of set) {
      const saving = Math.min(left, d.order(subtotals));
      saved.set(d, saved.get(d)! + saving);
      left -= saving;
    }
    if (before - left > best.saved) {
      const used = set.filter((d) => saved.get(d)! > 0);
      best = { saved: before - left, applied: used.map((d) => d.name), steps: used.map((d) => ({ label: d.title, amount: -saved.get(d)! })) };
    }
  }
  const paid = before - best.saved;
  const goods = sum(cart.lines.map((l) => toCents(l.unitCost) * l.quantity));
  const bags = sum(cart.lines.filter(isBag).map((l) => l.quantity));
  const card = paid > 0 ? Math.round(paid * 0.029) + 30 : 0;
  const contribution = paid - goods - toCents(s.perOrderCost) - toCents(s.perBagCost) * bags - card;
  const steps = list > before ? [{ label: "Subscription price", amount: before - list }, ...best.steps] : best.steps;
  return { list, before, paid, contribution, applied: best.applied, steps };
}
