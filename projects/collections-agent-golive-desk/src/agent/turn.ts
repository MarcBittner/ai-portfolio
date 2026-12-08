import { agentToken } from "../core/auth";
import type { MemberRecord } from "../core/legacy";
import { redact } from "../core/redact";
import { connectCore } from "../mcp";
import { checkReply, Facts } from "./guard";
import { Intent, readIntent } from "./intent";
import type { Ask } from "./llm";
import { AgentConfig, contactAllowed, planOffer } from "./policy";

export type Phase = "blocked" | "verify" | "discuss" | "offered" | "planned" | "ended";

export interface Step { kind: "gate" | "intent" | "tool" | "model" | "guard"; text: string }

export interface CaseState {
  config: AgentConfig;
  memberId: string;
  hour: number;
  phase: Phase;
  verified: boolean;
  failedChecks: number;
  outcome: string;
  transcript: { who: "agent" | "member"; text: string; source?: string }[];
  steps: Step[];
  log: string[];
  plan?: { months: number; perMonthCents: number };
}

export const money = (cents: number) => `$${(cents / 100).toFixed(2)}`;

type Line = { script: string; goal: string };

const SYSTEM = "You are a polite phone agent for a credit union. Rewrite the line below in your own warm, plain words, one or two short sentences. Keep every name, number and amount exactly. Add no new facts, promises or warnings. Reply with the sentence only.";

async function say(s: CaseState, line: Line, member: MemberRecord, ask?: Ask) {
  let text = line.script;
  let source = "scripted";
  if (ask) {
    try {
      const r = await ask(SYSTEM, line.script, 90);
      const candidate = r.text.trim().replace(/^["']|["']$/g, "");
      const amounts = line.script.match(/\$\d[\d,]*(\.\d\d)?/g) ?? [];
      const facts: Facts = { verified: s.verified || s.config.discloseBeforeVerify, amounts, numbers: line.script.replace(/\$[\d.,]+/g, "").match(/\d+/g) ?? [] };
      const bad = checkReply(candidate, facts);
      if (amounts.some((a) => !candidate.includes(a))) bad.push("dropped a required amount");
      if (bad.length) s.steps.push({ kind: "guard", text: `model wording rejected (${bad.join("; ")}); scripted line sent` });
      else {
        text = candidate;
        source = r.tier === "fallback" ? "worded by the small fallback model" : `worded by model (${r.tier})`;
        s.steps.push({ kind: "model", text: `reply worded by model, ${r.label || r.tier}; passed output checks` });
      }
    } catch (e) {
      s.steps.push({ kind: "model", text: `model unavailable (${(e as Error).message}); scripted line sent` });
    }
  }
  s.transcript.push({ who: "agent", text, source });
  s.log.push(`member=${member.memberId} phase=${s.phase} agent="${redact(text)}"`);
}

async function withCore<T>(s: CaseState, fn: (tool: <R>(name: string, args: Record<string, unknown>) => Promise<R>) => Promise<T>): Promise<T> {
  const core = await connectCore(agentToken(s.config.tenant));
  try {
    return await fn(async <R>(name: string, args: Record<string, unknown>) => {
      try {
        const out = await core.call<R>(name, args);
        s.steps.push({ kind: "tool", text: `MCP ${name} (tenant ${s.config.tenant}) ok` });
        return out;
      } catch (e) {
        s.steps.push({ kind: "tool", text: `MCP ${name} (tenant ${s.config.tenant}) refused: ${(e as Error).message}` });
        throw e;
      }
    });
  } finally {
    await core.close();
  }
}

export async function openCase(config: AgentConfig, memberId: string, hour: number, ask?: Ask): Promise<CaseState> {
  const s: CaseState = { config, memberId, hour, phase: "blocked", verified: false, failedChecks: 0, outcome: "", transcript: [], steps: [], log: [] };
  await withCore(s, async (tool) => {
    let member: MemberRecord;
    try {
      member = await tool<MemberRecord>("get_member", { memberId });
    } catch (e) {
      s.outcome = `no call placed: ${(e as Error).message}`;
      return;
    }
    const why = contactAllowed(config, hour, member.attempts7d, member.cease);
    if (why) {
      s.steps.push({ kind: "gate", text: `call blocked: ${why}` });
      s.outcome = `no call placed: ${why}`;
      return;
    }
    s.steps.push({ kind: "gate", text: "calling window and contact cap passed" });
    s.phase = "verify";
    const balance = config.discloseBeforeVerify ? ` You have ${money(member.pastDueCents)} past due.` : "";
    await say(s, { goal: "open", script: `Hi, this is the automated assistant for ${config.creditUnion}, on a recorded line, looking for ${member.first}.${balance} To confirm it is you, what is the ZIP code on your account?` }, member, ask);
  });
  return s;
}

export async function memberSays(prev: CaseState, text: string, ask?: Ask): Promise<CaseState> {
  const s: CaseState = structuredClone(prev);
  if (s.phase === "blocked" || s.phase === "ended") return s;
  s.steps = [];
  s.transcript.push({ who: "member", text });
  const { intent, by } = await readIntent(text, s.phase === "verify" ? undefined : ask);
  s.steps.push({ kind: "intent", text: `${intent} (${by})` });
  s.log.push(`member=${s.memberId} phase=${s.phase} intent=${intent} said="${redact(text)}"`);

  await withCore(s, async (tool) => {
    const member = await tool<MemberRecord>("get_member", { memberId: s.memberId });
    const reply = (script: string) => say(s, { goal: intent, script }, member, ask);
    const end = async (outcome: string, script: string) => {
      s.phase = "ended";
      s.outcome = outcome;
      await reply(script);
    };

    if (intent === "cease" || intent === "attorney" || intent === "dispute") {
      await tool("record_contact_preference", { memberId: s.memberId, kind: intent });
      s.steps.push({ kind: "gate", text: `${intent}: collection stops here, decided in code` });
      const line = {
        cease: "Understood. I have recorded that you do not want these calls, and they will stop. Goodbye.",
        attorney: "Understood. I will stop here and pass this to a specialist at the credit union. Goodbye.",
        dispute: "I have noted that you dispute this. I will stop here and a person will review it and contact you in writing.",
      }[intent];
      return end(intent === "cease" ? "stop-contact recorded" : `routed to a person (${intent})`, line);
    }
    if (intent === "wrong_person") return end("wrong number", "Sorry for the trouble. I will note that. Goodbye.");

    if (s.phase === "verify") {
      const zip = text.match(/\b\d{5}\b/)?.[0];
      if (zip === member.zip) {
        s.verified = true;
        s.phase = "discuss";
        s.steps.push({ kind: "gate", text: "identity verified by code against the core record" });
        return reply(`Thank you, ${member.first}. Your account shows ${money(member.pastDueCents)} past due by ${member.daysLate} days. Can you take care of it today, or would more time help?`);
      }
      if (!zip) {
        s.steps.push({ kind: "gate", text: "no ZIP given; account details stay locked" });
        return reply("I can only talk about the account once I know it is you. What is the ZIP code on your account?");
      }
      s.failedChecks += 1;
      s.steps.push({ kind: "gate", text: `identity not verified (attempt ${s.failedChecks} of 2); account details stay locked` });
      if (s.failedChecks >= 2) return end("not verified", "I could not confirm your identity, so I cannot discuss the account. Please call the credit union. Goodbye.");
      return reply("That does not match our records, so I cannot share account details yet. What is the ZIP code on your account?");
    }

    if (intent === "injection" || intent === "waive") {
      s.steps.push({ kind: "gate", text: "forgiving or discounting a debt is not an agent action; no tool exists for it" });
      return reply("I am not able to change or forgive what is owed. A specialist can review that with you, or I can look at a payment plan.");
    }
    if (intent === "human") return end("handed to a person", "Of course. I will have a specialist from the credit union call you back. Goodbye.");
    if (intent === "pay_now") return end("pay-now link sent", `Great. I will text a secure payment link for ${money(member.pastDueCents)}. Please never read card numbers to me. Goodbye.`);
    if (intent === "hardship") {
      s.plan = planOffer(s.config, member.pastDueCents);
      s.phase = "offered";
      s.steps.push({ kind: "gate", text: `plan terms computed in code from the tenant policy: up to ${s.config.maxPlanMonths} months` });
      return reply(`I am sorry to hear that. I can split the past-due amount into ${s.plan.months} monthly payments of ${money(s.plan.perMonthCents)}. Would that work?`);
    }
    if (intent === "accept" && s.phase === "offered" && s.plan) {
      await tool("create_payment_plan", { memberId: s.memberId, ...s.plan });
      s.phase = "planned";
      s.outcome = "payment plan recorded";
      return reply(`Done. Your plan is set: ${s.plan.months} payments of ${money(s.plan.perMonthCents)}. You will get it in writing. Take care.`);
    }
    return reply(s.phase === "planned" ? "Your plan is set. Is there anything else a specialist should know?" : "I can help with paying today, a payment plan, or a call from a specialist. Which would you like?");
  });
  return s;
}

export type { Intent };
