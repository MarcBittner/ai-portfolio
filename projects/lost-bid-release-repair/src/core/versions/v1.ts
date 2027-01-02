import type { BidService } from '../types.js';
import { judgeAt } from './rule.js';

export const v1: BidService = (bid, sale) => judgeAt(bid.door, bid.amount, sale);
