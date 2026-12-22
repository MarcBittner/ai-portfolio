import { describe, expect, it } from 'vitest';
import { backtest } from '../server/engine/backtest';
import { allCandles, CANDLE_COUNT, genCandles } from '../server/engine/candles';
import { BACKOFF_MS, fillDeltas, modeFor, SCHEDULE } from '../server/engine/exchange';
import { defaultRules, evaluateRule, normalizeRule, rsi, TEMPLATES, validateRule } from '../server/engine/rules';

const candles = allCandles();
const rule = (id: string) => defaultRules().find((r) => r.id === id)!;
const opening = { PUSD: 10000, NMB: 50, QTZ: 20 };

describe('synthetic candles', () => {
  it('are deterministic and the same length for both assets', () => {
    expect(genCandles('NMB')).toEqual(genCandles('NMB'));
    expect(candles.NMB).toHaveLength(CANDLE_COUNT);
    expect(candles.QTZ).toHaveLength(CANDLE_COUNT);
    expect(candles.NMB[0]!.c).toBe(42.5);
  });

  it('carry a scripted dip that the dip-buy rule catches', () => {
    let last: number | null = null;
    const fired: number[] = [];
    for (let i = 1; i < 80; i++) {
      if (evaluateRule(rule('r-dip'), { candles, i, balances: opening }, last).fire) {
        fired.push(i);
        last = i;
      }
    }
    expect(fired.some((i) => i >= 30 && i <= 36)).toBe(true);
  });
});

describe('rule validation', () => {
  it('accepts every default rule and template', () => {
    for (const r of defaultRules()) expect(validateRule(r)).toEqual([]);
    for (const t of TEMPLATES) expect(validateRule({ ...t.rule, enabled: true })).toEqual([]);
  });

  it('rejects bad input with a message per field', () => {
    const base = { name: 'x', asset: 'DOGE', condition: { kind: 'price_change', direction: 'sideways', windowCandles: 0, thresholdPct: 0 }, action: { side: 'hold', amount: -1 } };
    const errs = validateRule(base);
    expect(errs.length).toBeGreaterThanOrEqual(6);
    expect(validateRule(null)).toEqual(['rule must be an object']);
    expect(validateRule({ ...defaultRules()[0], condition: { kind: 'magic' } })).toContain('condition.kind must be price_change, indicator, interval or allocation');
  });

  it('normalize drops unknown fields', () => {
    const n = normalizeRule({ ...defaultRules()[0]!, $where: 'x', extra: 1 } as unknown as Record<string, unknown>);
    expect(Object.keys(n).sort()).toEqual(['action', 'also', 'asset', 'condition', 'cooldownCandles', 'enabled', 'name']);
  });
});

describe('evaluation', () => {
  it('interval rule fires on multiples only', () => {
    const r = rule('r-dca');
    expect(evaluateRule(r, { candles, i: 24, balances: opening }, null).fire).toBe(true);
    expect(evaluateRule(r, { candles, i: 25, balances: opening }, null).fire).toBe(false);
    expect(evaluateRule(r, { candles, i: 0, balances: opening }, null).fire).toBe(false);
  });

  it('cooldown suppresses a second firing', () => {
    const r = { ...rule('r-dip'), cooldownCandles: 24 };
    let i = 31;
    while (!evaluateRule(r, { candles, i, balances: opening }, null).fire && i < 40) i++;
    expect(evaluateRule(r, { candles, i: i + 1, balances: opening }, i).detail).toBe('cooling down');
  });

  it('rsi is 100 on a rising series and 50 on a flat one', () => {
    expect(rsi([1, 2, 3, 4, 5, 6], 5, 4)).toBe(100);
    expect(rsi([2, 2, 2, 2, 2, 2], 5, 4)).toBe(50);
    expect(rsi([1, 2], 1, 4)).toBeNull();
  });

  it('allocation rule uses portfolio share', () => {
    const r = { ...rule('r-reb'), condition: { kind: 'allocation' as const, op: 'above' as const, sharePct: 5 } };
    expect(evaluateRule(r, { candles, i: 10, balances: opening }, null).fire).toBe(true);
    expect(evaluateRule(r, { candles, i: 10, balances: { PUSD: 10000, NMB: 0, QTZ: 0 } }, null).fire).toBe(false);
  });
});

describe('two conditions joined by AND', () => {
  const candles = allCandles();
  const balances = { PUSD: 10000, NMB: 50, QTZ: 20 };
  const base = { id: 'x', ...normalizeRule(TEMPLATES.find((t) => t.id === 'dip-oversold')!.rule) };

  it('fires only when both hold', () => {
    for (let i = 0; i < CANDLE_COUNT; i++) {
      const at = { candles, i, balances };
      const both = evaluateRule(base, at, null).fire;
      const first = evaluateRule({ ...base, also: null }, at, null).fire;
      const second = evaluateRule({ ...base, condition: base.also!, also: null }, at, null).fire;
      expect(both).toBe(first && second);
    }
  });

  it('names the field of an invalid second condition', () => {
    expect(validateRule({ ...base, also: { kind: 'interval', everyCandles: 1 } })).toEqual(['also.everyCandles must be a whole number from 2 to 240']);
  });
});

describe('exchange helpers', () => {
  it('fill deltas are two-sided and exact', () => {
    expect(fillDeltas('buy', 'NMB', 2, 10.5)).toEqual({ NMB: 2, PUSD: -21 });
    expect(fillDeltas('sell', 'QTZ', 1.5, 100)).toEqual({ QTZ: -1.5, PUSD: 150 });
  });

  it('schedule and backoff are fixed', () => {
    expect(modeFor(2)).toBe('reject');
    expect(modeFor(3)).toBe('ok');
    expect(modeFor(2, 'timeout')).toBe('timeout');
    expect(Object.keys(SCHEDULE)).toEqual(['2', '4', '6', '8']);
    expect(BACKOFF_MS).toEqual([500, 1000, 2000]);
  });
});

describe('backtest', () => {
  it('returns rule and buy-and-hold series on the same candles', () => {
    const bt = backtest(rule('r-tp'), candles);
    expect(bt.series).toHaveLength(CANDLE_COUNT);
    expect(bt.series[0]!.rule).toBe(bt.series[0]!.hold);
    expect(bt.trades.length).toBeGreaterThanOrEqual(1);
    expect(bt.series.every((p) => Number.isFinite(p.rule) && Number.isFinite(p.hold))).toBe(true);
    const expectedHold = Math.round((5000 + (Math.round((5000 / 42.5) * 1e6) / 1e6) * candles.NMB[CANDLE_COUNT - 1]!.c) * 100) / 100;
    expect(bt.summary.holdFinal).toBe(expectedHold);
  });
});
