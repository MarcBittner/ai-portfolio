import { describe, expect, it } from 'vitest';
import { invoiceFor } from '../src/plain.js';

describe('the plain calculation, in tenths of an hour and cents', () => {
  it('takes the percent off only what is above 10,000 dollars', () => {
    // 40.0 h at 300 dollars = 12,000.00; 10 % of the 2,000.00 above = 200.00
    expect(invoiceFor({ tenths: 400, tenthDollars: 120_000 }, 10)).toEqual({ tenths: 400, discount: 20_000, total: 1_180_000 });
  });
  it('gives nothing off below the line or without an agreement', () => {
    expect(invoiceFor({ tenths: 10, tenthDollars: 100_000 }, 10).discount).toBe(0);
    expect(invoiceFor({ tenths: 400, tenthDollars: 120_000 }, 0).total).toBe(1_200_000);
  });
  it('rounds half a cent up', () => {
    // 10,000.10 dollars: 5 % of 0.10 is 0.005
    expect(invoiceFor({ tenths: 1, tenthDollars: 100_001 }, 5).discount).toBe(1);
  });
});
