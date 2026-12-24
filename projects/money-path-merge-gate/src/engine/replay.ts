import { match, priceSize, priceTime, round, type Priority, type Resting } from "./book.js";
import { retryIntake, strictIntake, type IntakeRule } from "./intake.js";
import {
  equity, feePerFill, feeRoundedUp, fundingRate, isLiquidatable, liquidationPrice, MAINTENANCE, markPrice,
  type Position, type Prices,
} from "./perp.js";
import type { Scenario } from "./scenario.js";

export interface Engine {
  priority: Priority;
  liquidationRef: (p: Prices) => number;
  fee: (price: number, size: number) => number;
  fundingCap: number;
  intake: IntakeRule;
  liqPrice: typeof liquidationPrice;
}

export const mainEngine: Engine = {
  priority: priceTime,
  liquidationRef: markPrice,
  fee: feePerFill,
  fundingCap: 0.001,
  intake: strictIntake,
  liqPrice: liquidationPrice,
};

export const patches = {
  none: {},
  lastPriceLiquidation: { liquidationRef: (p: Prices) => p.last },
  sizePriority: { priority: priceSize },
  roundFeeUp: { fee: feeRoundedUp },
  retryWithoutNonce: { intake: retryIntake },
  lowerFundingCap: { fundingCap: 0.0000125 },
  closedFormLiqPrice: {
    liqPrice: (long: boolean, entry: number, size: number, margin: number) =>
      Math.max(0, long ? (entry - margin / size) / (1 - MAINTENANCE) : (entry + margin / size) / (1 + MAINTENANCE)),
  },
} satisfies Record<string, Partial<Engine>>;

export type PatchId = keyof typeof patches;

export interface Outcome {
  fills: number;
  fillLog: string[];
  queueJumps: number;
  fees: number;
  liquidated: string[];
  healthyLiquidated: number;
  marginTaken: number;
  funding: number;
  duplicatesAccepted: number;
  duplicateNotional: number;
  accepted: number;
  liqPrices: string[];
}

export function replay(engine: Engine, sc: Scenario): Outcome {
  let book: Resting[] = sc.book;
  let fees = 0;
  let queueJumps = 0;
  const fillLog: string[] = [];
  for (const t of sc.takers) {
    const r = match(book, t.side, t.size, null, engine.priority);
    for (const f of r.fills) {
      const maker = book.find((o) => o.id === f.makerId)!;
      if (book.some((o) => o.side === maker.side && o.price === maker.price && o.seq < maker.seq
        && r.book.some((left) => left.id === o.id))) queueJumps++;
      fees += engine.fee(f.price, f.size);
      fillLog.push(`${f.makerId}@${f.price}x${f.size}`);
    }
    book = r.book;
  }

  const open = new Map<string, Position>(sc.positions.map((p) => [p.trader, p]));
  const liquidated: string[] = [];
  let healthyLiquidated = 0;
  let marginTaken = 0;
  let funding = 0;
  for (const tick of sc.ticks) {
    const ref = engine.liquidationRef(tick);
    const fair = markPrice(tick);
    const rate = fundingRate(fair, tick.oracle * 0.9995, engine.fundingCap);
    for (const [id, pos] of open) {
      funding += Math.abs(rate * pos.size * fair) / 60;
      if (!isLiquidatable(pos, ref)) continue;
      if (!isLiquidatable(pos, fair)) healthyLiquidated++;
      marginTaken += Math.max(0, equity(pos, ref));
      liquidated.push(id);
      open.delete(id);
    }
  }

  const seen = new Set<string>();
  let accepted = 0;
  let duplicatesAccepted = 0;
  let duplicateNotional = 0;
  for (const { order, at, notional } of sc.orders) {
    if (engine.intake(order, at, seen)) continue;
    const key = `${order.account}:${order.nonce}`;
    if (seen.has(key)) {
      duplicatesAccepted++;
      duplicateNotional += notional;
    }
    seen.add(key);
    accepted++;
  }

  const liqPrices = sc.positions.map((p) => engine.liqPrice(p.long, p.entry, p.size, p.margin).toFixed(6));
  return {
    fills: fillLog.length, fillLog, queueJumps, fees: round(fees), liquidated, healthyLiquidated,
    marginTaken: round(marginTaken), funding: round(funding), duplicatesAccepted, duplicateNotional, accepted, liqPrices,
  };
}
