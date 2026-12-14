import { grounded, type Chat } from "./llm.js";
import type { run } from "./burn.js";

const SYSTEM = "You write an infrastructure incident update for a CTO. Two short sentences, plain words. Use only the facts given and no other numbers.";
const ACTION = {
  page: "page the on-call engineer now and freeze deploys for this service",
  ticket: "open a ticket for this week; no one is woken up",
  none: "no alert; keep watching",
} as const;

export function facts(r: ReturnType<typeof run>): string {
  const firing = r.checks.find((c) => c.firing);
  const burn = firing ? `Burn rate ${firing.long_burn} times budget over ${firing.long}` : "No burn-rate rule firing";
  return `Service: ${r.service}. Situation: ${r.title}. ${burn}. Error budget used: ${r.budget_spent_pct}%. Decision: ${ACTION[r.severity as keyof typeof ACTION]}.`;
}

export async function write(r: ReturnType<typeof run>, chat: Chat, visitor: string) {
  const given = facts(r);
  const reply = await chat(SYSTEM, given, visitor, 80);
  if (!reply.text) return { text: given, tier: reply.tier, label: reply.label };
  if (!grounded(reply.text, given)) return { text: given, tier: reply.tier, label: `${reply.label}: draft rejected (number not in the facts), facts shown` };
  return { text: reply.text, tier: reply.tier, label: reply.label };
}
