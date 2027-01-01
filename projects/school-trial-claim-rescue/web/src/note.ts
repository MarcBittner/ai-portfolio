import { CLAIM_NAME, money } from "./advise";
import { pct, type Result, type Settings } from "./engine";

export interface NoteFacts { opening: string; claims: { id: string; name: string; status: string; text: string }[]; plan: string }

const RATING_TEXT = {
  full: "By our working estimate the trial can still meet federal evidence standards without reservations.",
  limited: "By our working estimate the trial can meet federal evidence standards only with reservations.",
  fails: "By our working estimate the trial no longer meets federal evidence standards.",
};
export const PROMISE = {
  main: "Offering the tool for a school year raises math scores.",
  learners: "It works for English learners.",
  version: "The result belongs to the version named in the proposal.",
  contrast: "Comparison classes work without AI.",
} as const;
const LEAD = { stands: "This stands.", limits: "This stands with limits.", lost: "We cannot claim this." };

/** The note in plain words, from the numbers on the screen. A model may only reword these sentences. */
export function noteFor(r: Result, plan: string[], s: Settings): NoteFacts {
  const a = r.schools;
  return {
    opening: `Week ${s.nowWeek} of ${s.testWeek}. ${a.lostTool} of ${a.tool} tool schools and ${a.lostComparison} of ${a.comparison} comparison schools are out of the analysis. ${RATING_TEXT[r.rating]} The chance of finding the expected effect is ${pct(r.power)}; the proposal planned ${pct(r.planned.power)}.`,
    claims: r.claims.map((c) => ({ id: c.id, name: CLAIM_NAME[c.id], status: c.status, text: `${LEAD[c.status]} ${c.say}` })),
    plan: plan.length ? `What we propose, for ${money(r.cost)} of ${money(s.budget)}: ${plan.join(" ")}` : "We propose no repair yet.",
  };
}

export function noteText(n: NoteFacts): string {
  return [n.opening, ...n.claims.map((c) => `${c.name}. We promised: “${PROMISE[c.id as keyof typeof PROMISE]}” ${c.text}`), n.plan].join("\n\n");
}
