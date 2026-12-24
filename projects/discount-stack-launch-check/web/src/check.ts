import { isBag, lineTotal, price, type Priced } from "./price";
import { runAll } from "./runner";
import type { Answer, Cart, Code, Settings } from "./types";

export interface Below { cart: Cart; today: Priced; launch: Priced }
export interface Missed { cart: Cart; launch: Priced; promised: number; got: number; error?: string }
export interface Result {
  below: Below[];
  belowToday: number;
  missed: Missed[];
  crashed: number;
  qualify: number;
  today: number;
  launch: number;
  growth: number | null;
  ready: boolean;
}

/** What the advert promises this cart, in cents. Zero when the cart does not qualify. */
export function promised(cart: Cart, s: Settings): number {
  const bags = cart.lines.filter((l) => isBag(l) && (s.includeSubscriptions || !l.sellingPlanAllocation));
  if (bags.reduce((n, l) => n + l.quantity, 0) < s.minQuantity) return 0;
  return bags.reduce((n, l) => n + Math.round((lineTotal(l) * s.percentage) / 100 + 1e-9), 0);
}

export function check(carts: Cart[], answers: Answer[], codes: Code[], s: Settings): Result {
  const r: Result = { below: [], belowToday: 0, missed: [], crashed: 0, qualify: 0, today: 0, launch: 0, growth: null, ready: false };
  const floor = Math.round(s.floor * 100);
  carts.forEach((cart, i) => {
    const answer = answers[i];
    const today = price(cart, null, codes, s);
    const launch = price(cart, answer, codes, s);
    r.today += today.contribution;
    r.launch += launch.contribution;
    if (!answer.ok) r.crashed++;
    if (today.contribution < floor) r.belowToday++;
    else if (launch.contribution < floor) r.below.push({ cart, today, launch });
    const promise = promised(cart, s);
    if (promise > 0) {
      r.qualify++;
      const got = launch.before - launch.paid;
      if (got < promise) r.missed.push({ cart, launch, promised: promise, got, error: answer.ok ? undefined : answer.error });
    }
  });
  r.below.sort((a, b) => a.launch.contribution - b.launch.contribution);
  if (r.launch > 0) r.growth = r.today / r.launch - 1;
  r.ready = !r.below.length && !r.missed.length && !r.crashed;
  return r;
}

export interface Option { settings: Settings; below: number; missed: number; launch: number; growth: number | null; ready: boolean }

/** The same code over the same carts, for three discount levels, with and without order codes and subscribers. */
export async function compare(code: string, carts: Cart[], codes: Code[], s: Settings): Promise<Option[]> {
  const out: Option[] = [];
  const levels = [...new Set([s.percentage, s.percentage - 5, s.percentage - 10].map((p) => Math.max(1, p)))];
  for (const percentage of levels) {
    for (const includeSubscriptions of [true, false]) {
      const answers = await runAll(code, carts, { ...s, percentage, includeSubscriptions });
      for (const orderDiscounts of [true, false]) {
        const settings = { ...s, percentage, includeSubscriptions, combinesWith: { ...s.combinesWith, orderDiscounts } };
        const r = check(carts, answers, codes, settings);
        out.push({ settings, below: r.below.length, missed: r.missed.length, launch: r.launch, growth: r.growth, ready: r.ready });
      }
    }
  }
  return out.sort((a, b) => Number(b.ready) - Number(a.ready) || b.settings.percentage - a.settings.percentage || b.launch - a.launch);
}
