import { evaluateRule } from './rules';
import { ASSET_IDS, QUOTE, r2, r6, type AssetId, type Candle, type Rule } from './types';

export const BACKTEST_CASH = 5000;
export const BACKTEST_ASSET_VALUE = 5000;

export type BacktestResult = {
  asset: AssetId;
  startNote: string;
  series: { i: number; rule: number; hold: number }[];
  trades: { i: number; side: 'buy' | 'sell'; qty: number; price: number }[];
  summary: { ruleFinal: number; holdFinal: number; rulePct: number; holdPct: number; trades: number };
};

export function backtest(rule: Rule, candles: Record<AssetId, Candle[]>): BacktestResult {
  const series = candles[rule.asset];
  const n = series.length;
  const p0 = series[0]!.c;
  const startQty = r6(BACKTEST_ASSET_VALUE / p0);
  const bal: Record<string, number> = { [QUOTE]: BACKTEST_CASH };
  for (const id of ASSET_IDS) bal[id] = 0;
  bal[rule.asset] = startQty;
  const out: BacktestResult['series'] = [];
  const trades: BacktestResult['trades'] = [];
  let last: number | null = null;
  for (let i = 0; i < n; i++) {
    const price = series[i]!.c;
    if (i > 0) {
      const ev = evaluateRule({ ...rule, enabled: true }, { candles, i, balances: bal }, last);
      if (ev.fire) {
        const qty = r6(rule.action.amount / price);
        if (rule.action.side === 'buy') {
          const cost = r6(qty * price);
          if (cost <= bal[QUOTE]!) {
            bal[QUOTE] = r6(bal[QUOTE]! - cost);
            bal[rule.asset] = r6(bal[rule.asset]! + qty);
            trades.push({ i, side: 'buy', qty, price });
            last = i;
          }
        } else if (qty <= bal[rule.asset]!) {
          bal[QUOTE] = r6(bal[QUOTE]! + r6(qty * price));
          bal[rule.asset] = r6(bal[rule.asset]! - qty);
          trades.push({ i, side: 'sell', qty, price });
          last = i;
        }
      }
    }
    out.push({
      i,
      rule: r2(bal[QUOTE]! + bal[rule.asset]! * price),
      hold: r2(BACKTEST_CASH + startQty * price),
    });
  }
  const end = out[n - 1]!;
  const start = BACKTEST_CASH + BACKTEST_ASSET_VALUE;
  return {
    asset: rule.asset,
    startNote: `Both start with ${BACKTEST_CASH} ${QUOTE} cash and ${BACKTEST_ASSET_VALUE} ${QUOTE} of ${rule.asset} at candle 0 (synthetic). Buy-and-hold never trades.`,
    series: out,
    trades,
    summary: {
      ruleFinal: end.rule,
      holdFinal: end.hold,
      rulePct: r2(((end.rule - start) / start) * 100),
      holdPct: r2(((end.hold - start) / start) * 100),
      trades: trades.length,
    },
  };
}
