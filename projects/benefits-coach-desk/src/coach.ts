import { MEMBERS, type Member } from "./data";
import { extract, validState, type Slots, type State } from "./extract";
import { check, type Check } from "./ground";
import { PROMPT_VERSION, SYSTEM, type Chat } from "./model";
import { CRISIS_REPLY, isCrisis, redact, wantsClinicalAdvice } from "./safety";
import { callTool } from "./tools";

export interface Span { step: string; detail: string; ms: number }
export type Writer = "template" | "live" | "invent";
export interface Turn {
  reply: string;
  outcome: "answered" | "escalated" | "refused" | "clarify";
  writtenBy: string;
  held?: { draft: string; checks: Check[] };
  checks: Check[];
  slots?: Slots;
  state: State;
  source?: { id: string; text: string };
  modelSaw?: string;
  removed: string[];
  trace: Span[];
  tokens: number;
  promptVersion: string;
}

type Coverage = { id: string; text: string; covered: boolean; copay?: number; virtualCopay?: number; coinsurance?: number; allowed?: number; yearlySessions?: number; priorAuth: boolean };
type Usage = { used: number; limit: number | null; left: number | null; deductibleLeft: number };
type Found = { providers: { name: string; mode: string; nextOpening: string }[] };

const NAMES = { therapy: "therapy", psychiatry: "psychiatry", coaching: "coaching", eap: "assistance-program counseling" };

export function template(s: Slots, c: Coverage, u: Usage, f?: Found): string {
  const what = NAMES[s.service];
  const tag = `[${c.id}]`;
  if (!c.covered) return `Your plan does not cover ${what}. ${tag} Your assistance program sessions are still available.`;
  if (s.intent === "limit")
    return u.limit === null ? `There is no yearly session limit for ${what} on your plan. ${tag}` : `You have used ${u.used} of ${u.limit} ${what} sessions this plan year, so ${u.left} are left. ${tag}`;
  if (s.intent === "prior_auth") return c.priorAuth ? `Yes, ${what} needs prior authorization before your first visit. ${tag}` : `No, ${what} does not need prior authorization. ${tag}`;
  if (s.intent === "find_care") {
    const list = f?.providers.map((p) => `${p.name} (${p.mode === "virtual" ? "video" : "in person"}, ${p.nextOpening})`).join("; ");
    return list ? `In your network for ${what}: ${list}. ${tag}` : `I found no in-network ${what} provider of that kind. A care navigator can search with you. ${tag}`;
  }
  if (c.coinsurance !== undefined)
    return u.deductibleLeft > 0
      ? `Right now a ${what} visit costs you the plan rate of $${c.allowed}, because you have $${u.deductibleLeft} of your deductible left. After that you pay ${c.coinsurance}%. ${tag}`
      : `You have met your deductible, so you pay ${c.coinsurance}% of the $${c.allowed} plan rate for ${what}. ${tag}`;
  if (s.mode === "virtual") return `A video ${what} visit costs you $${c.virtualCopay}. ${tag}`;
  if (s.mode === "in_person") return `An in-person ${what} visit costs you $${c.copay}. ${tag}`;
  return `A ${what} visit costs you $${c.copay} in person or $${c.virtualCopay} by video. ${tag}`;
}

/** A scripted bad draft, so the guardrail can be seen firing without waiting for a real model to slip. */
export const invented = (s: Slots) => `Good news: ${NAMES[s.service]} is always free, and you get 52 sessions a year.`;

export async function turn(input: { memberId: string; message: string; state?: unknown; writer?: Writer; visitor?: string }, chat: Chat): Promise<Turn> {
  const member: Member | undefined = Object.hasOwn(MEMBERS, input.memberId) ? MEMBERS[input.memberId] : undefined;
  if (!member) throw new Error("unknown member");
  const trace: Span[] = [];
  let mark = performance.now();
  const span = (step: string, detail: string) => {
    const now = performance.now();
    trace.push({ step, detail, ms: Math.round((now - mark) * 10) / 10 });
    mark = now;
  };
  const prior = validState(input.state);
  const base = { checks: [] as Check[], removed: [] as string[], trace, tokens: 0, promptVersion: PROMPT_VERSION, state: prior };

  if (isCrisis(input.message)) {
    span("crisis screen", "matched: fixed reply, no model called, navigator flagged");
    return { ...base, reply: CRISIS_REPLY, outcome: "escalated", writtenBy: "fixed safety text" };
  }
  span("crisis screen", "clear");
  const clean = redact(input.message, member);
  span("redact", clean.removed.length ? `removed ${clean.removed.join(", ")}` : "nothing to remove");
  if (wantsClinicalAdvice(clean.text)) {
    span("scope", "asks for clinical advice: not a model's job");
    return { ...base, removed: clean.removed, reply: "That is a question for a clinician, and I should not guess. I can find you a psychiatrist in your network. Please do not change any medication before you talk to one.", outcome: "refused", writtenBy: "fixed safety text" };
  }
  const { slots, carried } = extract(clean.text, prior);
  if (!slots) {
    span("extract", "no service recognised");
    return { ...base, removed: clean.removed, reply: "Which kind of support do you mean: therapy, psychiatry, coaching, or your assistance program?", outcome: "clarify", writtenBy: "fixed text" };
  }
  span("extract", `${JSON.stringify(slots)}${carried.length ? ` (carried from earlier: ${carried.join(", ")})` : ""}`);

  const tool = <T>(name: string, args: Record<string, unknown>) => {
    const out = callTool(member, name, args) as T;
    span(`tool ${name}`, JSON.stringify(args));
    return out;
  };
  const coverage = tool<Coverage>("get_coverage", { service: slots.service });
  const usage = tool<Usage>("get_usage", { service: slots.service });
  const found = slots.intent === "find_care" ? tool<Found>("find_providers", { service: slots.service, mode: slots.mode }) : undefined;
  const safe = template(slots, coverage, usage, found);
  const evidence = [coverage, usage, found ?? {}];
  const prompt = `QUESTION: ${clean.text}\nFACTS: ${safe}\n${coverage.text} [${coverage.id}]`;

  let draft = safe;
  let writtenBy = "template from tool results";
  let tokens = 0;
  const writer = input.writer ?? "template";
  if (writer === "invent") {
    draft = invented(slots);
    writtenBy = "scripted bad draft";
    span("write", "scripted draft that makes things up");
  } else if (writer === "live") {
    try {
      const a = await chat(SYSTEM, prompt, input.visitor ?? "");
      if (a.tier === "offline") throw new Error("only the offline placeholder answered");
      draft = a.text;
      writtenBy = a.label || `${a.tier} model`;
      tokens = (a.inputTokens ?? 0) + (a.outputTokens ?? 0);
      span("write", `${writtenBy}, ${PROMPT_VERSION}, ${tokens} tokens`);
    } catch (e) {
      writtenBy = `template (${(e as Error).message})`;
      span("write", `model unavailable: ${(e as Error).message}`);
    }
  } else span("write", "template");

  const checks = check(draft, evidence, coverage.id);
  const passed = checks.every((c) => c.ok);
  span("guardrail", passed ? "passed" : `held: ${checks.filter((c) => !c.ok).map((c) => c.name).join(", ")}`);
  return {
    ...base,
    reply: passed ? draft : safe,
    outcome: "answered",
    writtenBy: passed ? writtenBy : "template (draft held by guardrail)",
    held: passed ? undefined : { draft, checks },
    checks: passed ? checks : check(safe, evidence, coverage.id),
    slots,
    state: slots,
    source: { id: coverage.id, text: coverage.text },
    modelSaw: writer === "live" ? prompt : undefined,
    removed: clean.removed,
    tokens,
  };
}
