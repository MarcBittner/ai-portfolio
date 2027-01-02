import { EXTEND, type BidService } from '../types.js';
import { judgeAt } from './rule.js';

/** A second kind of faulty release: the 3 more minutes are counted from the old end. */
export const oldEnd: BidService = (bid, sale) => {
  const verdict = judgeAt(bid.door, bid.amount, sale);
  if (!verdict.accepted) return verdict;
  return { accepted: true, end: bid.door > sale.end - EXTEND ? sale.end + EXTEND : sale.end };
};

const STALE = 8_000;

/** A third kind: the step is compared with the highest bid as it was some seconds ago. */
export const staleStep: BidService = (bid, sale) => {
  let highest: number | null = null;
  for (const h of sale.history) if (h.at <= bid.door - STALE) highest = h.amount;
  return judgeAt(bid.door, bid.amount, sale, highest);
};
