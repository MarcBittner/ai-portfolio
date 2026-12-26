import { ageInDays, doubts, pick, readingsOf, type Question, type Replayed, type Tally } from "./engine";
import { per10 } from "./rules";
import type { Doubt, FactId, Guardrails, Route, Rule, Submission } from "./types";

export const ROUTE_SAYS: Record<Route, string> = {
  Quote: "Send to the quote queue",
  Refer: "Refer to a senior underwriter",
  Decline: "Decline and tell the broker",
};

export const SHORT: Record<FactId | "decline", string> = {
  ops: "what the business does",
  tiv: "the insured value",
  coast: "the distance to the coast",
  roof: "the roof age",
  sprinklers: "the sprinklers",
  losses: "the losses",
  decline: "to confirm the decline",
};

export const list = (xs: string[], join = "and") => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} ${join} ${xs.at(-1)}`);
export const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
export const rate = (n: number) => String(Math.round(n * 10) / 10);

export function askedText(qs: Question[]): string {
  const facts = qs.filter((q) => q.fact !== "decline").map((q) => SHORT[q.fact]);
  return qs.some((q) => q.fact === "decline") ? `Asks ${SHORT.decline}` : `Asks about ${list(facts)}`;
}

export function doubtText(s: Submission, fact: FactId, d: Doubt): string {
  const best = pick(s, fact);
  if (d === "missing") return "No document gives this.";
  if (d === "disagree") return "Two sources disagree.";
  if (d === "lowConfidence") return `The agent is only ${best!.conf}% sure it read this right.`;
  if (d === "brokerOnly") return "Only the broker says so.";
  const age = Math.min(...readingsOf(s, fact).map((r) => ageInDays(s, r)));
  return age === Infinity ? "The source has no date." : `The newest source is ${age} days old.`;
}

export const doubtsText = (s: Submission, fact: FactId, rule: Rule) =>
  doubts(s, fact, rule).map((d) => doubtText(s, fact, d)).join(" ");

export function ruleLines(r: Rule): string[] {
  const lines = ["A fact is open when no document gives it."];
  if (r.disagree) lines.push("A fact is open when two sources disagree.");
  if (r.lowConfidence) lines.push(`A fact is open when the agent is less than ${r.threshold}% sure it read it right.`);
  if (r.stale) lines.push(`A fact is open when its newest source is too old: over ${r.lossDays} days for a loss run, over ${r.otherDays} days for anything else.`);
  if (r.brokerOnly) lines.push("A fact is open when only the broker says so.");
  lines.push(
    r.ask === "every"
      ? "Ask the underwriter about every open fact."
      : "Ask the underwriter only when the answer could change the decision. Ask one question at a time and stop once the rest cannot matter.",
  );
  if (r.confirmDeclines) lines.push("If nobody was asked, a person confirms a decline before it goes to the broker.");
  return lines;
}

export function verdict(t: Tally, files: number, g: Guardrails): { ok: boolean; why: string[] } {
  const why: string[] = [];
  if (t.wrong > g.maxWrong) why.push(`${plural(t.wrong, "wrong decision")} ${t.wrong === 1 ? "gets" : "get"} through. Your limit is ${g.maxWrong}.`);
  if (per10(t.questions, files) > g.maxPer10) why.push(`${rate(per10(t.questions, files))} questions per 10 files. Your limit is ${rate(g.maxPer10)}.`);
  return { ok: !why.length, why };
}

export function changeSentence(set: Submission[], a: Tally, b: Tally): string {
  const flipped = (from: Replayed[], to: Replayed[]) => set.filter((_, i) => from[i].wrong && !to[i].wrong).map((s) => s.insured);
  const caught = flipped(a.files, b.files);
  const lost = flipped(b.files, a.files);
  const parts: string[] = [];
  if (caught.length) parts.push(`That change catches ${list(caught)}.`);
  if (lost.length) parts.push(`${caught.length ? "It also" : "That change"} lets ${lost.length} more wrong ${lost.length === 1 ? "decision" : "decisions"} through: ${list(lost)}.`);
  if (a.questions !== b.questions) parts.push(`${parts.length ? "Questions" : b.questions < a.questions ? "That change lets nothing new through. Questions" : "That change catches nothing new. Questions"} go from ${a.questions} to ${b.questions}.`);
  return parts.join(" ") || `That change makes no difference on these ${set.length} files.`;
}

/** What differs between two rules, as instructions. */
export function changesTo(from: Rule, to: Rule): string[] {
  const out: string[] = [];
  const flip = (key: "lowConfidence" | "disagree" | "stale" | "brokerOnly" | "confirmDeclines", name: string) =>
    from[key] !== to[key] && out.push(`turn ${to[key] ? "on" : "off"} "${name}"`);
  flip("disagree", SWITCH.disagree);
  flip("lowConfidence", SWITCH.lowConfidence);
  flip("stale", SWITCH.stale);
  flip("brokerOnly", SWITCH.brokerOnly);
  if (from.ask !== to.ask) out.push(`choose "${ASK[to.ask]}"`);
  flip("confirmDeclines", SWITCH.confirmDeclines);
  if (from.otherDays !== to.otherDays && to.stale) out.push(`accept other papers up to ${to.otherDays} days old`);
  return out;
}

export const SWITCH = {
  disagree: "Two sources disagree",
  lowConfidence: "The agent is unsure of its reading",
  stale: "The newest source is too old",
  brokerOnly: "Only the broker says so",
  confirmDeclines: "A person confirms each decline",
} as const;
export const ASK = { every: "About every open fact", decisive: "Only if the answer could change the decision" } as const;
