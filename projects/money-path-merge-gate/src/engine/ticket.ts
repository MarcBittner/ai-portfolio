import { averagePrice, match, round, type Resting, type Side } from "./book.js";
import { feePerFill, fundingRate, liquidationPrice } from "./perp.js";
import type { MoneyPath } from "./gate.js";

export const BALANCE = 10_000;

export interface Market { id: string; name: string; kind: "perp" | "prediction"; oracle: number; mid: number; maxLeverage: number; note: string; depth: number; step: number }
export const MARKETS: Market[] = [
  { id: "BTC-PERP", name: "Bitcoin perp", kind: "perp", oracle: 62000, mid: 62012, maxLeverage: 40, depth: 0.4, step: 6,
    note: "Crypto perp. The oracle updates around the clock." },
  { id: "STOCK-PERP", name: "Stock perp, market closed", kind: "perp", oracle: 340, mid: 351.5, maxLeverage: 10, depth: 9, step: 0.6,
    note: "The stock market is closed, so the oracle holds Friday's close while the chain stays open." },
  { id: "GOLD-PERP", name: "Gold perp", kind: "perp", oracle: 2650, mid: 2651, maxLeverage: 20, depth: 3, step: 0.5,
    note: "Commodity perp." },
  { id: "RATE-CUT-YES", name: "Prediction: rate cut in March, Yes", kind: "prediction", oracle: 0.62, mid: 0.62, maxLeverage: 1,
    depth: 900, step: 0.01, note: "Pays $1 if the event happens and $0 if not. No leverage, no liquidation." },
];

export function bookFor(m: Market): Resting[] {
  const book: Resting[] = [];
  for (let level = 1; level <= 10; level++) {
    for (const side of ["sell", "buy"] as const) {
      const price = round(m.mid + (side === "sell" ? level : -level) * m.step, 4);
      book.push({ id: `${side}${level}`, side, price, size: round(m.depth * (0.6 + level * 0.25), 4), seq: book.length });
    }
  }
  return book;
}

export interface TicketInput { market: string; side: Side; dollars: number; leverage: number }
export interface Quote {
  market: string; side: Side; size: number; filled: number; unfilled: number; average: number; slippageBps: number;
  levels: number; margin: number; notional: number; fee: number; liquidation: number | null;
  moveToLiquidationPct: number | null; lossOnTenPct: number; fundingPerDay: number; warnings: string[];
}

export function quote(input: TicketInput): Quote {
  const m = MARKETS.find((x) => x.id === input.market);
  if (!m) throw new Error("unknown market");
  if (input.side !== "buy" && input.side !== "sell") throw new Error("side must be buy or sell");
  if (!(input.dollars > 0 && input.dollars <= BALANCE)) throw new Error(`amount must be between $1 and $${BALANCE}`);
  if (!(input.leverage >= 1 && input.leverage <= m.maxLeverage)) throw new Error(`leverage on ${m.id} is 1x to ${m.maxLeverage}x`);
  const notional = input.dollars * input.leverage;
  const size = round(notional / m.mid, 4);
  const r = match(bookFor(m), input.side, size, null);
  const average = averagePrice(r.fills);
  const filled = round(size - r.unfilled, 4);
  const margin = round((filled * average) / input.leverage);
  const perp = m.kind === "perp";
  const liquidation = perp && input.leverage > 1 && filled
    ? round(liquidationPrice(input.side === "buy", average, filled, margin), 4) : null;
  const rate = perp ? fundingRate(m.mid, m.oracle, 0.001) : 0;
  const warnings: string[] = [];
  if (r.unfilled > 0) warnings.push(`The book runs out: ${r.unfilled} would not fill.`);
  if (perp && Math.abs(m.mid - m.oracle) / m.oracle > 0.01)
    warnings.push(`The book trades ${(((m.mid - m.oracle) / m.oracle) * 100).toFixed(1)}% away from the oracle.`);
  if (liquidation !== null && Math.abs(liquidation - average) / average < 0.05)
    warnings.push("A move under 5% closes this position.");
  return {
    market: m.id, side: input.side, size, filled, unfilled: r.unfilled, average: round(average, 4),
    slippageBps: filled ? round((Math.abs(average - m.mid) / m.mid) * 10_000, 1) : 0,
    levels: r.fills.length, margin, notional: round(filled * average), fee: round(feePerFill(average, filled)),
    liquidation, moveToLiquidationPct: liquidation === null ? null : round(((liquidation - average) / average) * 100, 2),
    lossOnTenPct: round(Math.min(margin, filled * average * 0.1)),
    fundingPerDay: round(rate * 24 * filled * average * (input.side === "buy" ? 1 : -1)), warnings,
  };
}

export type Switches = Record<MoneyPath, boolean>;
export const allOn = (): Switches => ({ matching: true, liquidation: true, funding: true, intake: true, fees: true });

export const SWITCH_EFFECT: Record<MoneyPath, string> = {
  intake: "Off: no new signed order is accepted, on any market.",
  matching: "Off: orders are accepted for cancel only; nothing matches.",
  liquidation: "Off: liquidations pause, so new leverage above 1x is refused.",
  funding: "Off: funding stops accruing; the ticket shows $0 a day.",
  fees: "Off: trades go through with no fee.",
};

export function place(input: TicketInput, on: Switches): { accepted: boolean; message: string; quote: Quote } {
  const q = quote(input);
  const reject = (message: string) => ({ accepted: false, message, quote: q });
  if (!on.intake) return reject("Rejected: signed order intake is switched off.");
  if (!on.matching) return reject("Rejected: matching is switched off. The venue is cancel only.");
  if (!on.liquidation && input.leverage > 1) return reject("Rejected: liquidations are paused, so leverage above 1x is refused.");
  if (!q.filled) return reject("Rejected: nothing on the book to fill.");
  const applied = { ...q, fee: on.fees ? q.fee : 0, fundingPerDay: on.funding ? q.fundingPerDay : 0 };
  return { accepted: true, message: `Filled ${applied.filled} at an average ${applied.average}.`, quote: applied };
}
