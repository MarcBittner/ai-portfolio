import { CLAIM_NAME, money } from "./advise";
import { pct, type Result, type Settings } from "./engine";

export interface NoteFacts { opening: string; claims: { id: string; name: string; status: string; text: string }[]; plan: string }

const RATING_TEXT = {
  full: "it can still meet federal evidence standards without reservations",
  limited: "it can meet federal evidence standards only with reservations",
  fails: "it no longer meets federal evidence standards",
};
export const PROMISE = {
  main: "We will test whether a school year with the tool raises math scores.",
  learners: "We will test whether it works for English learners.",
  version: "The result will belong to the tool version named in the proposal.",
  contrast: "The tool will be compared with classes that work without AI.",
} as const;
const LEAD = { stands: "This promise stands.", limits: "We can keep this within limits.", lost: "We cannot keep this promise." };

/** The note in plain words, from the numbers on the screen. A model may only reword these sentences. */
export function noteFor(now: Result, r: Result, plan: string[], s: Settings): NoteFacts {
  const a = now.schools;
  const after = plan.length ? ` If the steps below succeed, that chance becomes ${pct(r.power)}, and ${RATING_TEXT[r.rating]}.` : "";
  const over = r.cost - s.budget;
  return {
    opening: `Week ${s.nowWeek} of ${s.testWeek}. ${a.lostTool} of ${a.tool} tool schools and ${a.lostComparison} of ${a.comparison} comparison schools have left the study. As the trial stands, ${RATING_TEXT[now.rating]} by our working estimate. Its chance of finding the expected effect is ${pct(now.power)}; the proposal planned ${pct(now.planned.power)}.${after}`,
    claims: r.claims.map((c) => ({ id: c.id, name: CLAIM_NAME[c.id], status: c.status, text: `${LEAD[c.status]} ${c.say}` })),
    plan: plan.length ? `What we propose, for ${money(r.cost)}${over > 0 ? `, which is ${money(over)} more than the ${money(s.budget)} we have` : ` of ${money(s.budget)}`}: ${plan.join(" ")}` : "We propose no repair yet.",
  };
}

export function noteText(n: NoteFacts): string {
  return [n.opening, ...n.claims.map((c) => `${c.name}. We promised: “${PROMISE[c.id as keyof typeof PROMISE]}” ${c.text}`), n.plan].join("\n\n");
}
