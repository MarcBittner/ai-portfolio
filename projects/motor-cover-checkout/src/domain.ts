import { createHmac, timingSafeEqual } from 'node:crypto';
import type { Quote, Status } from './types';

export class Refused extends Error {
  constructor(readonly code: number, message: string) {
    super(message);
  }
}

export const MAX_ISSUE_ATTEMPTS = 3;

const INSURERS = [
  { insurer: 'Harbour Mutual', kind: 'Comprehensive' as const, rate: 0.0262 },
  { insurer: 'Kapas Takaful', kind: 'Takaful' as const, rate: 0.0249 },
  { insurer: 'Northgate General', kind: 'Comprehensive' as const, rate: 0.0281 },
  { insurer: 'Selera Takaful', kind: 'Takaful' as const, rate: 0.0274 },
];

const DISCOUNT_BY_CLAIM_FREE_YEARS = [0, 25, 30, 38, 45, 55];

// Money is integer cents throughout.
export function quotes(carValue: number, claimFreeYears: number): Quote[] {
  if (!Number.isInteger(carValue) || carValue < 5000 || carValue > 500000) {
    throw new Refused(400, 'Car value must be a whole number from 5,000 to 500,000.');
  }
  if (!Number.isInteger(claimFreeYears) || claimFreeYears < 0 || claimFreeYears > 5) {
    throw new Refused(400, 'Claim-free years must be 0 to 5.');
  }
  const pay = 100 - DISCOUNT_BY_CLAIM_FREE_YEARS[claimFreeYears];
  return INSURERS.map(({ insurer, kind, rate }) => ({ insurer, kind, premiumCents: Math.round(carValue * rate * pay) })).sort(
    (a, b) => a.premiumCents - b.premiumCents,
  );
}

const NEXT: Record<Status, Status[]> = {
  QUOTED: ['ID_CHECKED', 'ID_REVIEW'],
  ID_REVIEW: ['ID_CHECKED'],
  ID_CHECKED: ['PAID'],
  PAID: ['COVERED', 'REFUNDED'],
  COVERED: [],
  REFUNDED: [],
};

export function assertMove(from: Status, to: Status): void {
  if (!NEXT[from].includes(to)) throw new Refused(409, `An order that is ${from} cannot become ${to}.`);
}

export function sign(body: string, secret: string): string {
  return createHmac('sha256', secret).update(body).digest('hex');
}

export function verified(body: string, signature: string, secret: string): boolean {
  const want = Buffer.from(sign(body, secret));
  const got = Buffer.from(signature);
  return want.length === got.length && timingSafeEqual(want, got);
}
