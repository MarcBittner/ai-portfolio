import { money } from "./engine";
import type { Prices } from "./types";

export type Work = { what: string; inputTokens: number; outputTokens: number; reviewHours: number };
export type Client = { id: string; name: string; does: string; budget: number; estimate: { agentDollars: number; reviewHours: number }; before: Work[] };

export function summary(c: Client, here: Work[], p: Prices) {
  const work = [...c.before, ...here];
  const agentOf = (w: Work) => (w.inputTokens * p.inputPerM + w.outputTokens * p.outputPerM) / 1e6;
  const agent = work.reduce((n, w) => n + agentOf(w), 0);
  const hours = work.reduce((n, w) => n + w.reviewHours, 0);
  const cost = agent + hours * p.reviewHour;
  const estimate = c.estimate.agentDollars + c.estimate.reviewHours * p.reviewHour;
  let why: string | null = null;
  if (cost > estimate + 0.005) {
    const byReview = (hours - c.estimate.reviewHours) * p.reviewHour >= agent - c.estimate.agentDollars;
    const size = (w: Work) => (byReview ? w.reviewHours : agentOf(w));
    const top = work.reduce((a, b) => (size(b) > size(a) ? b : a));
    why = byReview
      ? `Review took ${hours.toFixed(1)} h against ${c.estimate.reviewHours} h estimated; the largest share was "${top.what}" (${top.reviewHours} h).`
      : `Agent cost was ${money(agent)} against ${money(c.estimate.agentDollars)} estimated; the largest share was "${top.what}" (${money(agentOf(top))}).`;
  }
  return { agent, hours, cost, estimate, left: c.budget - cost, why };
}
