import { type Contract, type Rules, type Shop, activeLine, addDays, basePrice, priceFor, storeInstant } from './rules';

export type Step =
  | { kind: 'view'; who: string | null; sku: string; quantity: number; at: number; mustBeCached?: boolean }
  | { kind: 'change'; sku: string; line: number; cents: number; at: number }
  | { kind: 'down' | 'up'; at: number };
export type CaseKind = 'dates' | 'quantity' | 'two-buyers' | 'price-change' | 'midnight' | 'outage' | 'repeat';
export interface Case { id: string; kind: CaseKind; title: string; steps: Step[] }

const MINUTE = 60_000;
const RULES: Rules = { lastDay: 'yes', calendar: 'store', higherContract: 'contract' };

const middle = (from: string, to: string): number => {
  const days = Math.floor((Date.parse(to) - Date.parse(from)) / 86_400_000 / 2);
  return storeInstant(addDays(from, days), 10, 0);
};

export const withPrice = (shop: Shop, line: number, cents: number): Shop =>
  ({ ...shop, contracts: shop.contracts.map((c) => (c.line === line ? { ...c, cents } : c)) });

/** Every place where the agreed rule can change its answer becomes a check. Nothing here looks at the code under test. */
export function buildCases(shop: Shop): Case[] {
  const cases: Case[] = [];
  const views = new Set<string>();
  const add = (kind: CaseKind, title: string, steps: Step[]) => cases.push({ id: `C${cases.length + 1}`, kind, title, steps });
  const single = (kind: CaseKind, title: string, who: string | null, sku: string, quantity: number, at: number) => {
    const key = [who, sku, quantity, at].join('|');
    if (views.has(key)) return;
    views.add(key);
    add(kind, title, [{ kind: 'view', who, sku, quantity, at }]);
  };

  for (const c of shop.contracts) {
    const what = `${c.account}, ${c.sku}, from ${c.minQuantity}`;
    single('dates', `${what}: the evening before the first day`, c.accountId, c.sku, c.minQuantity, storeInstant(addDays(c.from, -1), 17, 30));
    single('dates', `${what}: the morning of the first day`, c.accountId, c.sku, c.minQuantity, storeInstant(c.from, 9, 0));
    single('dates', `${what}: the morning of the last day`, c.accountId, c.sku, c.minQuantity, storeInstant(c.to, 9, 0));
    single('dates', `${what}: the evening of the last day`, c.accountId, c.sku, c.minQuantity, storeInstant(c.to, 17, 30));
    single('dates', `${what}: the morning after the last day`, c.accountId, c.sku, c.minQuantity, storeInstant(addDays(c.to, 1), 9, 0));
    const mid = middle(c.from, c.to);
    if (c.minQuantity > 1) {
      single('quantity', `${what}: one below the break`, c.accountId, c.sku, c.minQuantity - 1, mid);
      single('quantity', `${what}: one above the break`, c.accountId, c.sku, c.minQuantity + 1, mid);
    }
    single('quantity', `${what}: exactly at the break`, c.accountId, c.sku, c.minQuantity, mid);
  }

  for (const product of shop.products) {
    const lines = shop.contracts.filter((c) => c.sku === product.sku);
    const perAccount = lines.filter((c, i) => lines.findIndex((o) => o.accountId === c.accountId) === i);
    const first = perAccount[0];
    if (!first) continue;
    const { sku } = product;

    const pairs: [Contract, Contract | null][] = [
      ...perAccount.slice(1).map((other): [Contract, Contract] => [first, other]),
      [first, null],
    ];
    for (const [a, b] of pairs) {
      const from = b && b.from > a.from ? b.from : a.from;
      const to = b && b.to < a.to ? b.to : a.to;
      const at = from <= to ? middle(from, to) : middle(a.from, a.to);
      const quantity = a.minQuantity;
      const who = b?.accountId ?? null;
      if (priceFor(shop, a.accountId, sku, quantity, at, RULES) === priceFor(shop, who, sku, quantity, at, RULES)) continue;
      add('two-buyers', `${sku}: ${a.account} looks, then ${b?.account ?? 'a guest'}`, [
        { kind: 'view', who: a.accountId, sku, quantity, at },
        { kind: 'view', who, sku, quantity, at: at + MINUTE },
      ]);
    }

    for (const c of perAccount) {
      const at = middle(c.from, c.to);
      const quantity = c.minQuantity;
      const line = activeLine(shop, c.accountId, sku, quantity, at, RULES)!;
      // Below the base price as well, so the new price shows under either answer about higher contract prices.
      const cents = Math.max(1, Math.floor(Math.min(basePrice(product), line.cents) * 0.9));
      add('price-change', `${sku}: the price for ${c.account} changes between two visits`, [
        { kind: 'view', who: c.accountId, sku, quantity, at },
        { kind: 'change', sku, line: line.line, cents, at: at + MINUTE },
        { kind: 'view', who: c.accountId, sku, quantity, at: at + 2 * MINUTE },
      ]);
      add('midnight', `${sku}: ${c.account} looks just before and just after the contract ends`, [
        { kind: 'view', who: c.accountId, sku, quantity, at: storeInstant(c.to, 23, 50) },
        { kind: 'view', who: c.accountId, sku, quantity, at: storeInstant(addDays(c.to, 1), 0, 10) },
      ]);
    }

    const at = middle(first.from, first.to);
    const view = { kind: 'view' as const, who: first.accountId, sku, quantity: first.minQuantity };
    add('outage', `${sku}: pricing is down, then back`, [
      { kind: 'down', at },
      { ...view, at: at + MINUTE },
      { kind: 'up', at: at + 2 * MINUTE },
      { ...view, at: at + 5 * MINUTE },
    ]);
    add('repeat', `${sku}: the same buyer looks twice`, [
      { ...view, at },
      { ...view, at: at + MINUTE, mustBeCached: true },
    ]);
  }
  return cases;
}
