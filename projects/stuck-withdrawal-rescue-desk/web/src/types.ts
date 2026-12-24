export type Answer = 'GO' | 'UNSAFE' | 'NOT_NOW';
export type MoveName = 'send-again' | 'speed-up' | 'rebroadcast' | 'cancel';

export interface Move { move: MoveName; answer: Answer; reason: string; fee: string | null }
export interface Signature {
  nonce: number; kind: 'PAY' | 'CANCEL'; hash: string; raw: string; maxFee: string; tip: string; sent: string; seen: string;
}
export interface TraceLine { name: string; at: string; ms: number; facts: Record<string, string>; failed: boolean }
export interface Withdrawal {
  id: string; payee: string; amount: string; units: string; minutes: number; nonce: number;
  phase: 'OPEN' | 'CONFIRMING' | 'PAID' | 'CANCELLED' | 'REVERTED' | 'FOREIGN';
  state: string; signatures: Signature[]; moves: Move[]; traceId: string; trace: TraceLine[];
}
export interface Step { withdrawal: string; nonce: number; move: string; answer: Answer; reason: string }
export interface Desk {
  version: number;
  wallet: { address: string; token: string; dusd: string; eth: string };
  chain: { block: number; nextNonce: number; baseFeeGwei: string; ceilingGwei: string; confirmations: number };
  headline: { blocker: string | null; waiting: string[]; waitingAmount: string; steps: Step[]; open: number; confirming: number };
  withdrawals: Withdrawal[];
  books: { onChain: number; ledger: number; ledgerAmount: string; paidTwice: string[]; bookedNotOnChain: string[] };
  events: { withdrawal: string; type: string; detail: string; at: string; published: boolean }[];
  bus: string;
  created?: string;
}
export interface Rehearsal { withdrawal: string; steps: string[]; payments: number; paidOut: string; owed: string }
export interface CheckResult {
  headline: string; warnings: string[];
  rows: { withdrawal: string; nonce: number; state: string; moves: { move: string; answer: Answer; reason: string; fees: { max: number; tip: number } | null }[] }[];
}
