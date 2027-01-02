import { EXTEND, type Ms, type SaleState, type Verdict } from '../types.js';

/** What both versions of the bid service do once they have settled on a time and a highest bid. */
export function judgeAt(time: Ms, amount: number, sale: SaleState, highest = sale.highest): Verdict {
  if (time > sale.end) return { accepted: false, reason: 'ended' };
  if (amount < (highest === null ? sale.opening : highest + sale.step)) return { accepted: false, reason: 'low' };
  return { accepted: true, end: Math.max(sale.end, time + EXTEND) };
}
