import type { Dataset, Line } from "./data.ts";

export type Rules = {
  maxPriceAgeDays: number; minMarginPct: number; tierADiscountPct: number; maxLineValue: number;
  requireCert: boolean; holdExport: boolean; requireStock: boolean;
};

export const EVERYTHING: Rules = { maxPriceAgeDays: 730, minMarginPct: 0, tierADiscountPct: 0, maxLineValue: 1_000_000, requireCert: false, holdExport: false, requireStock: false };

export const PROPOSED: Rules = { maxPriceAgeDays: 90, minMarginPct: 18, tierADiscountPct: 4, maxLineValue: 25000, requireCert: true, holdExport: true, requireStock: true };

export type Decision = { line: number; route: "auto" | "buyer"; price: number | null; reason: string; wrong: string };

export function decide(line: Line, data: Dataset, rules: Rules): Decision {
  const part = data.parts.find((p) => p.part === line.part)!;
  const cust = data.customers.find((c) => c.id === line.customer)!;
  const price = Math.round(line.lastPrice * (cust.tier === "A" ? 1 - rules.tierADiscountPct / 100 : 1) * 100) / 100;
  const buyer = (reason: string): Decision => ({ line: line.id, route: "buyer", price: null, reason, wrong: "" });
  if (rules.holdExport && part.exportControlled && !cust.exportLicence) return buyer("Export hold");
  if (rules.requireCert && part.needsCert && !part.certOnFile) return buyer("Certificate missing");
  if (rules.requireStock && line.qty > part.stock) return buyer("Short stock");
  if (line.priceAgeDays > rules.maxPriceAgeDays) return buyer("Price too old");
  if (((price - part.unitCost) / price) * 100 < rules.minMarginPct) return buyer("Margin below floor");
  if (line.qty * price > rules.maxLineValue) return buyer("Over the value limit");

  let wrong = "";
  if (line.buyerAction === "declined") wrong = "Sent a quote the buyer refused";
  else if (line.buyerAction === "held") wrong = "Sent a quote the buyer held back";
  else if (price < line.buyerPrice! * 0.98) wrong = "Priced below the buyer";
  else if (price > line.buyerPrice! * 1.02) wrong = "Priced above the buyer";
  return { line: line.id, route: "auto", price, reason: "Auto-quoted", wrong };
}

export type Score = {
  decisions: Decision[]; lines: number; auto: number; coveragePct: number; wrong: number; dollarsAtRisk: number;
  hoursSaved: number; byReason: [string, number][]; byWrong: [string, number][];
};

export const COVERAGE_GATE = 30;

export function replay(data: Dataset, rules: Rules): Score {
  const decisions = data.lines.map((l) => decide(l, data, rules));
  const byReason = new Map<string, number>();
  const byWrong = new Map<string, number>();
  let auto = 0, wrong = 0, dollars = 0, hours = 0;
  decisions.forEach((d, i) => {
    const l = data.lines[i];
    if (d.route === "buyer") return void byReason.set(d.reason, (byReason.get(d.reason) ?? 0) + 1);
    auto++;
    if (d.wrong) {
      wrong++;
      dollars += l.qty * d.price!;
      byWrong.set(d.wrong, (byWrong.get(d.wrong) ?? 0) + 1);
    } else hours += l.hRead + l.hPrice + l.hStock + l.hCert + l.hApprove;
  });
  const sorted = (m: Map<string, number>) => [...m].sort((a, b) => b[1] - a[1]);
  return {
    decisions, lines: data.lines.length, auto, coveragePct: Math.round((auto / data.lines.length) * 100), wrong,
    dollarsAtRisk: Math.round(dollars), hoursSaved: Math.round(hours), byReason: sorted(byReason), byWrong: sorted(byWrong),
  };
}

export const goLive = (s: Score) => s.wrong === 0 && s.coveragePct >= COVERAGE_GATE;

export type Ask = { id: string; from: string; says: string; change: Partial<Rules> };

export const ASKS: Ask[] = [
  { id: "all", from: "Chief executive", says: "Stop holding quotes. Send every one automatically.", change: EVERYTHING },
  { id: "old", from: "Sales lead", says: "Reuse any price from the last two years. Repricing is what slows us down.", change: { maxPriceAgeDays: 730 } },
  { id: "cert", from: "Operations", says: "Skip the certificate check. Purchasing can chase paper afterwards.", change: { requireCert: false } },
];

export function answerAsk(data: Dataset, current: Rules, ask: Ask): { verdict: "no" | "yes"; text: string; score: Score } {
  // An ask is weighed against rules that pass the gate, or nothing would look worse than "send everything".
  const own = goLive(replay(data, current));
  const base = own ? current : PROPOSED;
  const basis = own ? "your current rules" : "a rule set that passes the gate (yours does not yet)";
  const before = replay(data, base);
  const score = replay(data, { ...base, ...ask.change });
  const extraAuto = score.auto - before.auto;
  const extraWrong = score.wrong - before.wrong;
  if (extraWrong <= 0) return { verdict: "yes", score, text: `Yes. On the ${score.lines} past lines this sends ${extraAuto} more quotes and no more wrong ones, compared with ${basis}.` };
  const top = score.byWrong[0];
  return {
    verdict: "no", score,
    text: `No, not like that. Compared with ${basis}, on the ${score.lines} past lines it sends ${extraAuto} more quotes, and the count of wrong quotes goes up by ${extraWrong}, with $${(score.dollarsAtRisk - before.dollarsAtRisk).toLocaleString("en-US")} of more quoted value at risk. Most common: ${top[0].toLowerCase()} (${top[1]}). We can get you the speed another way: fix what holds the lines back, one reason at a time.`,
  };
}
