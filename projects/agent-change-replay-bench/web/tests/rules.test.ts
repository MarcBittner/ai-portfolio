import { describe, expect, it } from 'vitest';
import { type Rules, priceFor, storeInstant } from '../bench/rules';
import { parseContracts, parseProducts } from '../bench/tables';
import { sampleContracts, sampleProducts } from '../bench/sample';

const AGREED: Rules = { lastDay: 'yes', calendar: 'store', higherContract: 'contract' };
const products = parseProducts(sampleProducts);
const shop = { products, contracts: parseContracts(sampleContracts, products) };
const price = (who: string | null, sku: string, qty: number, at: number, rules = AGREED) => priceFor(shop, who, sku, qty, at, rules);

describe('the agreed price, worked out by hand from the sample tables', () => {
  const spring = storeInstant('2026-04-10', 10, 0);

  it('takes the highest quantity break reached', () => {
    expect(price('harbor-clinics', 'GLV-100', 9, spring)).toBe(980);
    expect(price('harbor-clinics', 'GLV-100', 10, spring)).toBe(895);
  });
  it('gives guests and accounts without a contract the sale price, or the list price', () => {
    expect(price(null, 'GLV-100', 1, spring)).toBe(1240);
    expect(price(null, 'LMP-7', 1, spring)).toBe(24900);
    expect(price('mesa-vets', 'STR-20', 4, spring)).toBe(1890);
  });
  it('counts the last day in store time, also when UTC is already on the next day', () => {
    const evening = storeInstant('2026-06-30', 17, 30);
    expect(new Date(evening).toISOString()).toBe('2026-07-01T00:30:00.000Z');
    expect(price('harbor-clinics', 'GLV-100', 1, evening)).toBe(980);
    expect(price('harbor-clinics', 'GLV-100', 1, evening, { ...AGREED, calendar: 'utc' })).toBe(1240);
    expect(price('harbor-clinics', 'GLV-100', 1, evening, { ...AGREED, lastDay: 'no' })).toBe(1240);
    expect(price('harbor-clinics', 'GLV-100', 1, storeInstant('2026-07-01', 0, 1))).toBe(1240);
  });
  it('knows that store time is one hour closer to UTC in summer', () => {
    expect(new Date(storeInstant('2026-01-15', 9, 0)).toISOString()).toBe('2026-01-15T17:00:00.000Z');
  });
  it('charges the contract price or the lower one, whichever the client chose', () => {
    expect(price('harbor-clinics', 'LMP-7', 1, spring)).toBe(26200);
    expect(price('harbor-clinics', 'LMP-7', 1, spring, { ...AGREED, higherContract: 'lower' })).toBe(24900);
  });
});

describe('reading a pasted table', () => {
  const read = (row: string) => () => parseContracts(`account,sku,min_qty,unit_price,valid_from,valid_to\n${row}`, products);

  it('reads quoted names and money', () => {
    expect(parseContracts('account,sku,min_qty,unit_price,valid_from,valid_to\n"Oak, Ltd",GLV-100,1,$1.05,2026-01-01,2026-02-28', products))
      .toMatchObject([{ accountId: 'oak-ltd', account: 'Oak, Ltd', cents: 105 }]);
  });
  it('names the line and the reason when a row cannot be used', () => {
    expect(read('Oak,NOPE,1,1.00,2026-01-01,2026-02-01')).toThrow(/Line 2.*NOPE/);
    expect(read('Oak,GLV-100,0,1.00,2026-01-01,2026-02-01')).toThrow(/Line 2.*min_qty/);
    expect(read('Oak,GLV-100,1,abc,2026-01-01,2026-02-01')).toThrow(/Line 2.*unit_price/);
    expect(read('Oak,GLV-100,1,1.00,2026-02-30,2026-03-01')).toThrow(/Line 2.*valid_from/);
    expect(read('Oak,GLV-100,1,1.00,2026-03-01,2026-02-01')).toThrow(/Line 2.*before/);
    expect(() => parseContracts('a,b\n1,2', products)).toThrow(/first line/i);
    expect(() => parseContracts('', products)).toThrow(/first line/i);
  });
  it('refuses two prices for the same buyer, item, break and day', () => {
    expect(read('Oak,GLV-100,1,1.00,2026-01-01,2026-02-01\nOak,GLV-100,1,1.10,2026-02-01,2026-03-01')).toThrow(/Line 3.*line 2/);
  });
});
