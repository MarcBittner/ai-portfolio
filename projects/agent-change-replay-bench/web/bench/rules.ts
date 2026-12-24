export type LastDay = 'yes' | 'no';
export type Calendar = 'store' | 'utc';
export type HigherContract = 'contract' | 'lower';
export interface Rules { lastDay: LastDay; calendar: Calendar; higherContract: HigherContract }
export type RuleName = keyof Rules;

export interface Product { sku: string; name: string; pack: string; listCents: number; saleCents: number | null }
export interface Contract {
  accountId: string; account: string; sku: string; minQuantity: number; cents: number; from: string; to: string; line: number;
}
export interface Shop { products: Product[]; contracts: Contract[] }

export const STORE_ZONE = 'America/Los_Angeles';
export const ON_REQUEST = 'Price on request';

const storeParts = new Intl.DateTimeFormat('en-CA', {
  timeZone: STORE_ZONE, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
});
const partsAt = (at: number) => Object.fromEntries(storeParts.formatToParts(at).map((p) => [p.type, p.value]));

export const dayOf = (at: number, calendar: Calendar): string => {
  if (calendar === 'utc') return new Date(at).toISOString().slice(0, 10);
  const p = partsAt(at);
  return `${p.year}-${p.month}-${p.day}`;
};

export const storeClock = (at: number): string => {
  const p = partsAt(at);
  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}`;
};

/** The instant at which the store's wall clock shows this time. */
export function storeInstant(day: string, hour: number, minute: number): number {
  const wanted = Date.parse(`${day}T00:00:00Z`) + (hour * 60 + minute) * 60_000;
  const shown = (at: number) => Date.parse(`${storeClock(at).replace(' ', 'T')}:00Z`);
  let at = wanted;
  // Twice, because the first guess can sit on the other side of a daylight saving change.
  for (let i = 0; i < 2; i += 1) at += wanted - shown(at);
  return at;
}

export const addDays = (day: string, n: number): string =>
  new Date(Date.parse(`${day}T00:00:00Z`) + n * 86_400_000).toISOString().slice(0, 10);

export const money = (cents: number): string => `$${(cents / 100).toFixed(2)}`;

export const basePrice = (p: Product): number => p.saleCents ?? p.listCents;

export function activeLine(shop: Shop, who: string | null, sku: string, quantity: number, at: number, rules: Rules): Contract | undefined {
  const day = dayOf(at, rules.calendar);
  return shop.contracts
    .filter((c) => c.accountId === who && c.sku === sku && c.minQuantity <= quantity && c.from <= day
      && (rules.lastDay === 'yes' ? day <= c.to : day < c.to))
    .sort((a, b) => b.minQuantity - a.minQuantity)[0];
}

/** The rule as agreed with the client. It is written apart from the change under test and shares no code with it. */
export function priceFor(shop: Shop, who: string | null, sku: string, quantity: number, at: number, rules: Rules): number {
  const product = shop.products.find((p) => p.sku === sku);
  if (!product) throw new Error(`No product ${sku}`);
  const base = basePrice(product);
  const line = activeLine(shop, who, sku, quantity, at, rules);
  if (!line) return base;
  return rules.higherContract === 'lower' ? Math.min(base, line.cents) : line.cents;
}
