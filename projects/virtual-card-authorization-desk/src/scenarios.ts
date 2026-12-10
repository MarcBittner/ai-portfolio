import { Authorizer, CARDS, type AuthRequest, type Decision } from "./engine.ts";

export type Scenario = {
  id: string;
  title: string;
  story: string;
  /** What a correct processor charges in total. */
  expectCents: number;
  /** Requests in one group arrive at the same instant. */
  groups: (AuthRequest & { riskMs?: number })[][];
};

const req = (key: string, cardId: string, merchant: string, amountCents: number, riskMs?: number) => ({ key, cardId, merchant, amountCents, riskMs });

export const SCENARIOS: Scenario[] = [
  {
    id: "retry",
    title: "Network retries the charge",
    story: "The reply is lost on the way back, so the network sends the same $15.99 authorization three times.",
    expectCents: 1599,
    groups: [1, 2, 3].map(() => [req("txn-1001", "streaming", "STREAMBOX.COM 866-555", 1599)]),
  },
  {
    id: "race",
    title: "Two charges at the same instant",
    story: "The shopping card has a $200 monthly limit. Two $120 purchases arrive together. Only one fits.",
    expectCents: 12000,
    groups: [[req("txn-2001", "shopping", "Northside Outfitters", 12000), req("txn-2002", "shopping", "Gadget Barn", 12000)]],
  },
  {
    id: "stolen",
    title: "Stolen card number",
    story: "The streaming card number leaks and someone tries it at an electronics store.",
    expectCents: 0,
    groups: [[req("txn-3001", "streaming", "Gadget Barn", 2400)]],
  },
  {
    id: "paused",
    title: "Paused subscription renews",
    story: "The cardholder paused the gym card. The gym bills it anyway.",
    expectCents: 0,
    groups: [[req("txn-4001", "gym", "IRONWORKS GYM", 4500)]],
  },
  {
    id: "reuse",
    title: "Same request id, new amount",
    story: "A buggy integration reuses a request id for a different amount. It must not be treated as a retry or charged.",
    expectCents: 1599,
    groups: [[req("txn-5001", "streaming", "Streambox *Monthly", 1599)], [req("txn-5001", "streaming", "Streambox *Monthly", 2399)]],
  },
  {
    id: "slow",
    title: "Risk check is slow",
    story: "A dependency takes 900 ms and the network gives up at 250 ms. A $15.99 renewal should still go through.",
    expectCents: 1599,
    groups: [[req("txn-6001", "streaming", "STREAMBOX.COM 866-555", 1599, 900)]],
  },
];

export async function runScenario(id: string, safe: boolean) {
  const scenario = SCENARIOS.find((s) => s.id === id);
  if (!scenario) return null;
  const auth = new Authorizer(CARDS, { safe });
  const decisions: Decision[] = [];
  for (const group of scenario.groups) decisions.push(...(await Promise.all(group.map(({ riskMs, ...r }) => auth.authorize(r, riskMs)))));
  const audit = auth.audit();
  return {
    id,
    safe,
    decisions,
    ...audit,
    expectCents: scenario.expectCents,
    correct: audit.chargedCents === scenario.expectCents && audit.doubleCharges === 0 && audit.overLimitCents === 0,
  };
}
