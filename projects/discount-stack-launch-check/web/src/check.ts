import { isBag, price, type Priced } from "./price";
import { runAll } from "./runner";
import type { Answer, Cart, Code, Settings } from "./types";

export interface Below { cart: Cart; today: Priced; launch: Priced }
/** promised and got are everything taken off the cart, other codes included, in cents. */
export interface Differs { cart: Cart; today: Priced; launch: Priced; promised: number; got: number; error?: string }
export interface Result {
  below: Below[];
  belowToday: number;
  missed: Differs[];
  /** Carts that pay less than the advert says. */
  extra: Differs[];
  /** Carts the offer is not for, on which the function fails all the same. */
  failed: Differs[];
  crashed: number;
  qualify: number;
  today: number;
  launch: number;
  growth: number | null;
  unknownCodes: number;
  ready: boolean;
}

/** The discount the advert promises this cart, written as the answer of a function that does exactly that. Null when the cart does not qualify. */
export function promise(cart: Cart, s: Settings): Answer | null {
  const bags = cart.lines.filter((l) => isBag(l) && (s.includeSubscriptions || !l.sellingPlanAllocation));
  if (bags.reduce((n, l) => n + l.quantity, 0) < s.minQuantity) return null;
  const targets = bags.map((l) => ({ cartLine: { id: l.id } }));
  return { ok: true, operations: [{ productDiscountsAdd: { selectionStrategy: "ALL", candidates: [{ targets, value: { percentage: { value: s.percentage } } }] } }] };
}

export function check(carts: Cart[], answers: Answer[], codes: Code[], s: Settings): Result {
  const r: Result = { below: [], belowToday: 0, missed: [], extra: [], failed: [], crashed: 0, qualify: 0, today: 0, launch: 0, growth: null, unknownCodes: 0, ready: false };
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
    if (cart.code && !codes.some((c) => c.code === cart.code)) r.unknownCodes++;
    const advert = promise(cart, s);
    if (advert) r.qualify++;
    const due = advert ? price(cart, advert, codes, s) : today;
    const differs: Differs = { cart, today, launch, promised: due.before - due.paid, got: launch.before - launch.paid, error: answer.ok ? undefined : answer.error };
    if (differs.got < differs.promised) r.missed.push(differs);
    else if (differs.got > differs.promised) r.extra.push(differs);
    else if (!answer.ok) r.failed.push(differs);
  });
  r.below.sort((a, b) => a.launch.contribution - b.launch.contribution);
  if (r.launch > 0) r.growth = r.today / r.launch - 1;
  r.ready = !r.below.length && !r.missed.length && !r.extra.length && !r.crashed;
  return r;
}

export interface Option { settings: Settings; below: number; missed: number; extra: number; launch: number; growth: number | null; ready: boolean }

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
        out.push({ settings, below: r.below.length, missed: r.missed.length, extra: r.extra.length, launch: r.launch, growth: r.growth, ready: r.ready });
      }
    }
  }
  return out.sort((a, b) => Number(b.ready) - Number(a.ready) || b.settings.percentage - a.settings.percentage || b.launch - a.launch);
}
