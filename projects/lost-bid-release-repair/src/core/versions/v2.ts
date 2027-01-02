import type { BidService } from '../types.js';
import { judgeAt } from './rule.js';

/** Takes the bid from a queue. The fault: it judges by the time a worker picked the bid up. */
export const v2: BidService = (bid, sale) => judgeAt(bid.worker, bid.amount, sale);
