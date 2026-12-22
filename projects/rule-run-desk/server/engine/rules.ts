import { ASSET_IDS, QUOTE, type AssetId, type Candle, type Condition, type Rule } from './types';

const isInt = (v: unknown): v is number => typeof v === 'number' && Number.isInteger(v);
const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const rec = (v: unknown): Record<string, unknown> | null =>
  typeof v === 'object' && v !== null && !Array.isArray(v) ? (v as Record<string, unknown>) : null;

function validateCondition(input: unknown, field: 'condition' | 'also'): string[] {
  const c = rec(input);
  if (!c) return [`${field} is required`];
  const errs: string[] = [];
  switch (c.kind) {
    case 'price_change':
      if (c.direction !== 'drop' && c.direction !== 'rise') errs.push('condition.direction must be drop or rise');
      if (!isInt(c.windowCandles) || c.windowCandles < 1 || c.windowCandles > 48) errs.push('condition.windowCandles must be a whole number from 1 to 48');
      if (!isNum(c.thresholdPct) || c.thresholdPct <= 0 || c.thresholdPct > 50) errs.push('condition.thresholdPct must be above 0 and at most 50');
      break;
    case 'indicator':
      if (c.indicator !== 'rsi') errs.push('condition.indicator must be rsi');
      if (!isInt(c.period) || c.period < 2 || c.period > 50) errs.push('condition.period must be a whole number from 2 to 50');
      if (c.op !== 'above' && c.op !== 'below') errs.push('condition.op must be above or below');
      if (!isNum(c.level) || c.level < 1 || c.level > 99) errs.push('condition.level must be from 1 to 99');
      break;
    case 'interval':
      if (!isInt(c.everyCandles) || c.everyCandles < 2 || c.everyCandles > 240) errs.push('condition.everyCandles must be a whole number from 2 to 240');
      break;
    case 'allocation':
      if (c.op !== 'above' && c.op !== 'below') errs.push('condition.op must be above or below');
      if (!isNum(c.sharePct) || c.sharePct < 1 || c.sharePct > 99) errs.push('condition.sharePct must be from 1 to 99');
      break;
    default:
      errs.push('condition.kind must be price_change, indicator, interval or allocation');
  }
  return field === 'also' ? errs.map((e) => e.replace(/^condition/, 'also')) : errs;
}

export function validateRule(input: unknown): string[] {
  const r = rec(input);
  if (!r) return ['rule must be an object'];
  const errs: string[] = [];
  if (typeof r.name !== 'string' || r.name.trim().length < 2 || r.name.trim().length > 60) {
    errs.push('name must be 2 to 60 characters');
  }
  if (!ASSET_IDS.includes(r.asset as AssetId)) errs.push('asset must be NMB or QTZ');
  const a = rec(r.action);
  if (!a) errs.push('action is required');
  else {
    if (a.side !== 'buy' && a.side !== 'sell') errs.push('action.side must be buy or sell');
    if (!isNum(a.amount) || a.amount <= 0 || a.amount > 5000) errs.push(`action.amount must be above 0 and at most 5000 ${QUOTE}`);
  }
  errs.push(...validateCondition(r.condition, 'condition'));
  if (r.also !== undefined && r.also !== null) errs.push(...validateCondition(r.also, 'also'));
  if (r.cooldownCandles !== undefined && (!isInt(r.cooldownCandles) || r.cooldownCandles < 0 || r.cooldownCandles > 240)) {
    errs.push('cooldownCandles must be a whole number from 0 to 240');
  }
  if (r.enabled !== undefined && typeof r.enabled !== 'boolean') errs.push('enabled must be true or false');
  return errs;
}

function normalizeCondition(c: Record<string, unknown>): Condition {
  let condition: Condition;
  switch (c.kind) {
    case 'price_change':
      condition = { kind: 'price_change', direction: c.direction as 'drop' | 'rise', windowCandles: c.windowCandles as number, thresholdPct: c.thresholdPct as number };
      break;
    case 'indicator':
      condition = { kind: 'indicator', indicator: 'rsi', period: c.period as number, op: c.op as 'above' | 'below', level: c.level as number };
      break;
    case 'interval':
      condition = { kind: 'interval', everyCandles: c.everyCandles as number };
      break;
    default:
      condition = { kind: 'allocation', op: c.op as 'above' | 'below', sharePct: c.sharePct as number };
  }
  return condition;
}

export function normalizeRule(input: Record<string, unknown>): Omit<Rule, 'id'> {
  const a = input.action as Record<string, unknown>;
  const condition = normalizeCondition(input.condition as Record<string, unknown>);
  const also = input.also ? normalizeCondition(input.also as Record<string, unknown>) : null;
  return {
    name: (input.name as string).trim(),
    asset: input.asset as AssetId,
    enabled: input.enabled === undefined ? true : (input.enabled as boolean),
    condition,
    also,
    action: { side: a.side as 'buy' | 'sell', amount: a.amount as number },
    cooldownCandles: input.cooldownCandles === undefined ? 12 : (input.cooldownCandles as number),
  };
}

export function describeRule(rule: Pick<Rule, 'asset' | 'condition' | 'also'>): string {
  const first = describeCondition(rule.asset, rule.condition);
  return rule.also ? `${first} AND ${describeCondition(rule.asset, rule.also)}` : first;
}

export function describeCondition(asset: AssetId, c: Condition): string {
  switch (c.kind) {
    case 'price_change':
      return `${asset} ${c.direction === 'drop' ? 'falls' : 'rises'} ${c.thresholdPct}% or more within ${c.windowCandles} candles`;
    case 'indicator':
      return `RSI(${c.period}) of ${asset} is ${c.op} ${c.level}`;
    case 'interval':
      return `every ${c.everyCandles} candles`;
    case 'allocation':
      return `${asset} is ${c.op} ${c.sharePct}% of the portfolio`;
  }
}

export type EvalCtx = { candles: Record<AssetId, Candle[]>; i: number; balances: Record<string, number> };
export type EvalResult = { fire: boolean; detail: string };

export function rsi(closes: number[], i: number, period: number): number | null {
  if (i < period) return null;
  let gain = 0;
  let loss = 0;
  for (let k = i - period + 1; k <= i; k++) {
    const d = closes[k]! - closes[k - 1]!;
    if (d >= 0) gain += d;
    else loss -= d;
  }
  if (gain === 0 && loss === 0) return 50;
  if (loss === 0) return 100;
  return 100 - 100 / (1 + gain / loss);
}

export function portfolioValue(ctx: EvalCtx): number {
  let v = ctx.balances[QUOTE] ?? 0;
  for (const id of ASSET_IDS) v += (ctx.balances[id] ?? 0) * ctx.candles[id][ctx.i]!.c;
  return v;
}

export function evaluateRule(rule: Rule, ctx: EvalCtx, lastFiredCandle: number | null): EvalResult {
  if (lastFiredCandle !== null && ctx.i - lastFiredCandle < rule.cooldownCandles) {
    return { fire: false, detail: 'cooling down' };
  }
  const first = evaluateCondition(rule.asset, rule.condition, ctx);
  if (!first.fire || !rule.also) return first;
  const second = evaluateCondition(rule.asset, rule.also, ctx);
  return { fire: second.fire, detail: `${first.detail}; ${second.detail}` };
}

function evaluateCondition(asset: AssetId, cond: Condition, ctx: EvalCtx): EvalResult {
  const { i } = ctx;
  const series = ctx.candles[asset];
  switch (cond.kind) {
    case 'price_change': {
      if (i < cond.windowCandles) return { fire: false, detail: 'not enough history' };
      const base = series[i - cond.windowCandles]!.c;
      const change = ((series[i]!.c - base) / base) * 100;
      const hit = cond.direction === 'drop' ? change <= -cond.thresholdPct : change >= cond.thresholdPct;
      return { fire: hit, detail: `${asset} moved ${change.toFixed(1)}% over ${cond.windowCandles} candles (rule: ${cond.direction} of ${cond.thresholdPct}%)` };
    }
    case 'indicator': {
      const v = rsi(series.map((c) => c.c), i, cond.period);
      if (v === null) return { fire: false, detail: 'not enough history' };
      const hit = cond.op === 'above' ? v > cond.level : v < cond.level;
      return { fire: hit, detail: `RSI(${cond.period}) of ${asset} is ${v.toFixed(1)} (rule: ${cond.op} ${cond.level})` };
    }
    case 'interval': {
      const hit = i > 0 && i % cond.everyCandles === 0;
      return { fire: hit, detail: `candle ${i} is a multiple of ${cond.everyCandles}` };
    }
    case 'allocation': {
      const total = portfolioValue(ctx);
      const share = total > 0 ? (((ctx.balances[asset] ?? 0) * series[i]!.c) / total) * 100 : 0;
      const hit = cond.op === 'above' ? share > cond.sharePct : share < cond.sharePct;
      return { fire: hit, detail: `${asset} is ${share.toFixed(1)}% of the portfolio (rule: ${cond.op} ${cond.sharePct}%)` };
    }
  }
}

export function defaultRules(): Rule[] {
  return [
    { id: 'r-dip', name: 'Dip buy', asset: 'NMB', enabled: true, condition: { kind: 'price_change', direction: 'drop', windowCandles: 6, thresholdPct: 5 }, action: { side: 'buy', amount: 500 }, cooldownCandles: 24 },
    { id: 'r-tp', name: 'Take profit', asset: 'NMB', enabled: true, condition: { kind: 'price_change', direction: 'rise', windowCandles: 12, thresholdPct: 8 }, action: { side: 'sell', amount: 400 }, cooldownCandles: 24 },
    { id: 'r-dca', name: 'Daily DCA', asset: 'QTZ', enabled: true, condition: { kind: 'interval', everyCandles: 24 }, action: { side: 'buy', amount: 100 }, cooldownCandles: 0 },
    { id: 'r-stop', name: 'Stop loss', asset: 'QTZ', enabled: true, condition: { kind: 'price_change', direction: 'drop', windowCandles: 12, thresholdPct: 10 }, action: { side: 'sell', amount: 600 }, cooldownCandles: 48 },
    { id: 'r-reb', name: 'Rebalance', asset: 'NMB', enabled: true, condition: { kind: 'allocation', op: 'above', sharePct: 20 }, action: { side: 'sell', amount: 300 }, cooldownCandles: 48 },
  ];
}

export type Template = { id: string; label: string; rule: Omit<Rule, 'id' | 'enabled'> };
export const TEMPLATES: Template[] = [
  { id: 'dip-oversold', label: 'Dip buy, only when oversold', rule: { name: 'Oversold dip buy', asset: 'NMB', condition: { kind: 'price_change', direction: 'drop', windowCandles: 6, thresholdPct: 5 }, also: { kind: 'indicator', indicator: 'rsi', period: 14, op: 'below', level: 40 }, action: { side: 'buy', amount: 300 }, cooldownCandles: 24 } },
  { id: 'dip-buy', label: 'Dip buy', rule: { name: 'Dip buy', asset: 'NMB', condition: { kind: 'price_change', direction: 'drop', windowCandles: 6, thresholdPct: 5 }, action: { side: 'buy', amount: 500 }, cooldownCandles: 24 } },
  { id: 'take-profit', label: 'Take profit', rule: { name: 'Take profit', asset: 'NMB', condition: { kind: 'price_change', direction: 'rise', windowCandles: 12, thresholdPct: 8 }, action: { side: 'sell', amount: 400 }, cooldownCandles: 24 } },
  { id: 'dca', label: 'Daily DCA', rule: { name: 'Daily DCA', asset: 'QTZ', condition: { kind: 'interval', everyCandles: 24 }, action: { side: 'buy', amount: 100 }, cooldownCandles: 0 } },
  { id: 'stop-loss', label: 'Stop loss', rule: { name: 'Stop loss', asset: 'QTZ', condition: { kind: 'price_change', direction: 'drop', windowCandles: 12, thresholdPct: 10 }, action: { side: 'sell', amount: 600 }, cooldownCandles: 48 } },
  { id: 'rebalance', label: 'Rebalance', rule: { name: 'Rebalance', asset: 'NMB', condition: { kind: 'allocation', op: 'above', sharePct: 20 }, action: { side: 'sell', amount: 300 }, cooldownCandles: 48 } },
  { id: 'rsi-oversold', label: 'RSI oversold buy', rule: { name: 'RSI oversold buy', asset: 'QTZ', condition: { kind: 'indicator', indicator: 'rsi', period: 14, op: 'below', level: 30 }, action: { side: 'buy', amount: 250 }, cooldownCandles: 24 } },
];
