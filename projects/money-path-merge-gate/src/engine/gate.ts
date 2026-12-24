import { mainEngine, patches, replay, type Outcome, type PatchId } from "./replay.js";
import { replayScenario } from "./scenario.js";

export type MoneyPath = "matching" | "liquidation" | "funding" | "intake" | "fees";
export const PATHS: Record<MoneyPath, string> = {
  matching: "Order matching",
  liquidation: "Margin and liquidation",
  funding: "Funding",
  intake: "Signed order intake",
  fees: "Fees",
};

export interface Change {
  id: string;
  title: string;
  author: "agent" | "engineer";
  touches: MoneyPath[];
  surface: string;
  patch: PatchId;
  intended: boolean;
  diff: string[];
}

export const CHANGES: Change[] = [
  {
    id: "c1", author: "agent", patch: "lastPriceLiquidation", touches: ["liquidation"], surface: "backend", intended: false,
    title: "Liquidate on last trade price so liquidations react faster",
    diff: ["- const ref = markPrice(tick);", "+ const ref = tick.last;"],
  },
  {
    id: "c2", author: "agent", patch: "sizePriority", touches: ["matching"], surface: "trading system", intended: false,
    title: "Fill larger resting orders first to touch fewer makers",
    diff: ["- a.price - b.price || a.seq - b.seq", "+ a.price - b.price || b.size - a.size"],
  },
  {
    id: "c3", author: "agent", patch: "retryWithoutNonce", touches: ["intake"], surface: "backend", intended: false,
    title: "Let the mobile app retry a timed-out order",
    diff: ["- if (seen.has(`${o.account}:${o.nonce}`)) return \"nonce already used\";", "+ // retries resend the same signed order"],
  },
  {
    id: "c4", author: "engineer", patch: "roundFeeUp", touches: ["fees"], surface: "backend", intended: false,
    title: "Round each fill's fee to whole cents",
    diff: ["- return price * size * TAKER_FEE_RATE;", "+ return Math.ceil(price * size * TAKER_FEE_RATE * 100) / 100;"],
  },
  {
    id: "c5", author: "engineer", patch: "lowerFundingCap", touches: ["funding"], surface: "trading system", intended: true,
    title: "Lower the hourly funding cap, as agreed with the product lead",
    diff: ["- fundingCap: 0.001,", "+ fundingCap: 0.0000125,"],
  },
  {
    id: "c6", author: "agent", patch: "closedFormLiqPrice", touches: ["liquidation"], surface: "web terminal", intended: false,
    title: "Simplify the liquidation price shown on the order ticket",
    diff: ["- (d * entry - margin / size) / (d - MAINTENANCE)", "+ long ? (entry - margin / size) / (1 - MAINTENANCE)",
      "+      : (entry + margin / size) / (1 + MAINTENANCE)"],
  },
  {
    id: "c7", author: "agent", patch: "none", touches: [], surface: "mobile", intended: false,
    title: "Draw candle wicks in the chart theme colour",
    diff: ["- stroke={wickGrey}", "+ stroke={theme.candle}"],
  },
];

export interface Finding { label: string; main: string; change: string; differs: boolean; breach: boolean }
export interface GateResult {
  id: string;
  tier: 1 | 2 | 3;
  verdict: "blocked" | "two-reviewers" | "one-reviewer" | "auto-merge";
  reason: string;
  findings: Finding[];
}

const usd = (n: number) => `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const changedFills = (a: Outcome, b: Outcome) =>
  Array.from({ length: Math.max(a.fills, b.fills) }, (_, i) => i).filter((i) => a.fillLog[i] !== b.fillLog[i]).length;

export function tierOf(touches: MoneyPath[]): 1 | 2 | 3 {
  if (!touches.length) return 3;
  return touches.some((p) => p === "matching" || p === "liquidation" || p === "intake") ? 1 : 2;
}

export function runGate(change: Change): GateResult {
  const sc = replayScenario();
  const a = replay(mainEngine, sc);
  const b = replay({ ...mainEngine, ...patches[change.patch] }, sc);
  const moved = changedFills(a, b);
  const liqChanged = a.liqPrices.filter((p, i) => p !== b.liqPrices[i]).length;
  const row = (label: string, main: number, next: number, fmt: (n: number) => string = String, bad = false): Finding =>
    ({ label, main: fmt(main), change: fmt(next), differs: main !== next, breach: bad && next > main });
  const findings: Finding[] = [
    row("Fills that changed", 0, moved),
    row("Fills that jumped the queue at one price", a.queueJumps, b.queueJumps, String, true),
    row("Positions liquidated", a.liquidated.length, b.liquidated.length),
    row("Liquidated while healthy at mark price", a.healthyLiquidated, b.healthyLiquidated, String, true),
    row("Margin left in liquidated accounts, taken", a.marginTaken, b.marginTaken, usd),
    row("Duplicate orders accepted", a.duplicatesAccepted, b.duplicatesAccepted, String, true),
    row("Notional traded twice", a.duplicateNotional, b.duplicateNotional, usd, true),
    row("Fees charged", a.fees, b.fees, usd),
    row("Funding paid", a.funding, b.funding, usd),
    row("Liquidation prices that changed", 0, liqChanged),
  ];
  const tier = tierOf(change.touches);
  const breaches = findings.filter((f) => f.breach);
  const differs = findings.some((f) => f.differs);
  if (breaches.length) {
    return { id: change.id, tier, findings, verdict: "blocked",
      reason: `Breaks a money rule: ${breaches.map((f) => f.label.toLowerCase()).join("; ")}.` };
  }
  if (differs && !change.intended) {
    return { id: change.id, tier, findings, verdict: "blocked",
      reason: "Money outputs differ from main, and the change does not say they should." };
  }
  if (differs) {
    return { id: change.id, tier, findings, verdict: "two-reviewers",
      reason: "Money outputs differ as the change says they will. Two people read the numbers below and sign." };
  }
  if (tier === 3) {
    return { id: change.id, tier, findings, verdict: "auto-merge",
      reason: "No money path touched and the replay is identical." };
  }
  return { id: change.id, tier, findings, verdict: "one-reviewer",
    reason: "Replay is identical. A person still reads a change on a money path." };
}
