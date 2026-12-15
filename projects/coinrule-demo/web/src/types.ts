import type { Attempt, AssetId, Mode, OrderStatus, Rule } from '../../server/engine/types';

export type { AssetId, Rule };

export type RuleRow = Rule & { lastFiredCandle: number | null };

export type OrderRow = {
  id: string;
  seq: number;
  key: string;
  ruleId: string;
  ruleName: string;
  reason: string;
  candleIndex: number;
  side: 'buy' | 'sell';
  asset: AssetId;
  amount: number;
  price: number;
  qty: number;
  mode: Mode;
  scheduled: boolean;
  status: OrderStatus;
  attempts: Attempt[];
  exchangeOrderId: string | null;
  deadLetterReason: string | null;
  repairs: number;
  reconciled: boolean;
};

export type LogRow = { seq: number; ts: string; level: 'info' | 'warn' | 'error'; msg: string; orderId: string | null };
export type LedgerRow = { seq: number; entryId: string; account: string; delta: number; kind: 'opening' | 'fill' | 'adjustment'; orderId: string | null; note: string; hash: string };
export type AccountRow = { account: string; ledger: number; exchange: number; diff: number; status: 'match' | 'mismatch' };
export type Unmatched = { orderId: string | null; exchangeOrderId: string; side: string; asset: string; qty: number; price: number; reason: string };

export type State = {
  session: { cursor: number; total: number; quote: string };
  rules: RuleRow[];
  orders: OrderRow[];
  log: LogRow[];
  ledger: LedgerRow[];
  reconcile: { accounts: AccountRow[]; unmatched: Unmatched[] };
};

export type BacktestOut = {
  ruleName: string;
  asset: AssetId;
  startNote: string;
  series: { i: number; rule: number; hold: number }[];
  trades: { i: number; side: 'buy' | 'sell'; qty: number; price: number }[];
  summary: { ruleFinal: number; holdFinal: number; rulePct: number; holdPct: number; trades: number };
};
