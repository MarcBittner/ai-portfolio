export const ASSET_IDS = ['NMB', 'QTZ'] as const;
export type AssetId = (typeof ASSET_IDS)[number];
export const QUOTE = 'PUSD';
export const ASSET_NAMES: Record<AssetId, string> = {
  NMB: 'Nimbus (synthetic asset)',
  QTZ: 'Quartzel (synthetic asset)',
};

export type Candle = { i: number; o: number; h: number; l: number; c: number };

export type Condition =
  | { kind: 'price_change'; direction: 'drop' | 'rise'; windowCandles: number; thresholdPct: number }
  | { kind: 'indicator'; indicator: 'rsi'; period: number; op: 'above' | 'below'; level: number }
  | { kind: 'interval'; everyCandles: number }
  | { kind: 'allocation'; op: 'above' | 'below'; sharePct: number };

export type Rule = {
  id: string;
  name: string;
  asset: AssetId;
  enabled: boolean;
  condition: Condition;
  also?: Condition | null;
  action: { side: 'buy' | 'sell'; amount: number };
  cooldownCandles: number;
};

export type Mode = 'ok' | 'timeout' | 'late' | 'reject' | 'double';
export const MODES: Mode[] = ['ok', 'timeout', 'late', 'reject', 'double'];
export type OrderStatus = 'pending' | 'submitted' | 'filled' | 'dead_letter';

export type Attempt = {
  n: number;
  mode: Mode;
  outcome: 'filled' | 'open' | 'rejected' | 'timeout';
  atMs: number;
  backoffMs?: number;
  note: string;
};

export const r6 = (x: number) => Math.round(x * 1e6) / 1e6;
export const r2 = (x: number) => Math.round(x * 100) / 100;
