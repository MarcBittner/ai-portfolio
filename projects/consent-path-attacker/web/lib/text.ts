import type { Coverage, Everyday, Finding, FixResult, Look, Plan, RandomRun, Recheck } from "./types";

export const number = (n: number) => n.toLocaleString("en-US");
export const seconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`;
export const plural = (n: number, one: string, many = one + "s") => `${number(n)} ${n === 1 ? one : many}`;

export type Role = "child" | "parent" | "customer" | "partner" | "nobody";

export function role(who: string): Role {
  const w = who.toLowerCase();
  if (w.includes("child") || w.includes("player")) return "child";
  if (w.includes("parent")) return "parent";
  if (w.includes("partner")) return "partner";
  if (w.includes("server") || w.includes("game")) return "customer";
  return "nobody";
}

/** A pair of calls that broke a rule at least once is a finding, so the rate is shown as it was counted. */
export function rate(f: Finding): string {
  if (!f.race) return "";
  return `Sent at the same moment ${f.race.tries} times. The rule broke ${f.race.broke} of ${f.race.tries} times.`;
}

export function pretty(text: string | undefined): string {
  if (!text) return "";
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

export interface LogLine {
  type: string;
  by: string;
  about: string;
}

export function log(look: Look): LogLine[] {
  try {
    const { events } = JSON.parse(look.events.answer ?? "") as { events: Record<string, unknown>[] };
    return events.map((e) => ({
      type: String(e.type),
      by: String(e.by ?? ""),
      about: ["feature", "consent_id", "code_id", "result", "status"].filter((k) => k in e).map((k) => `${k}: ${e[k]}`).join(", "),
    }));
  } catch {
    return [];
  }
}

export function chat(look: Look): string {
  try {
    const f = JSON.parse(look.read.answer ?? "").features?.open_chat;
    if (f) return f.enabled ? "open chat is on" : "open chat is off";
  } catch {
    /* the answer is shown as it is */
  }
  return `the read answered ${look.read.status}`;
}

/** True when the read shows open chat on and the event list of the same child holds no yes. */
export function chatWithoutYes(look: Look): boolean {
  const events = log(look);
  return events.length > 0 && chat(look) === "open chat is on" && !events.some((e) => e.type === "consent.approved");
}

/** What the run did not look at, in plain words. It is shown before what it did look at. */
export function notCovered(c: Coverage, name: (call: string) => string): string[] {
  const out: string[] = [];
  if (c.calls_without_a_rule.length) out.push(`Calls without a rule: ${c.calls_without_a_rule.map(name).join(", ")}. A hole there would not be seen.`);
  if (c.pairs_not_tried.length) out.push(`Never tried: ${c.pairs_not_tried.join("; ")}.`);
  if (c.calls_that_never_succeeded.length) out.push(`Never answered with success: ${c.calls_that_never_succeeded.map(name).join(", ")}.`);
  if (c.pairs_at_once_not_sent) out.push(`${plural(c.pairs_at_once_not_sent, "pair")} of calls not sent at the same moment.`);
  if (!c.every_state_up_to_max_length_seen) out.push(`The budget ended before every order of up to ${c.max_length} calls was tried.`);
  out.push(`A hole that needs more than ${c.max_length} calls, and a hole that no rule describes.`);
  return out;
}

export interface Check {
  ok: boolean;
  text: string;
}

export function fixChecks(f: FixResult, proof: Recheck | null, everyday: Everyday[] | null): Check[] {
  const out: Check[] = [];
  if (proof && !proof.valid) out.push({ ok: false, text: `The proof could not be sent again. ${proof.why ?? ""}`.trim() });
  else out.push({ ok: f.proof_gone, text: `The same proof, sent again: the rule broke ${f.proof_record} times.` });
  out.push({ ok: f.rule_clean, text: f.rule_clean ? "The whole search, same budget: no other way to break this rule was found." : "The whole search, same budget: this rule was broken again." });
  out.push({ ok: f.nothing_new, text: f.nothing_new ? "No new rule was broken." : `Rules broken that held before: ${f.new.join(", ")}.` });
  const works = everyday?.filter((e) => e.works).length ?? 0;
  out.push({ ok: f.everyday_ok, text: `Everyday paths that still work: ${works} of ${everyday?.length ?? 0}.` });
  return out;
}

export function randomText(r: RandomRun, found: number): string {
  const sent = `A plain random order sent ${number(r.calls)} calls in the same budget`;
  return `${sent} and broke ${plural(r.broken.length, "rule")}. The attacker broke ${plural(found, "rule")}. The random order sends one call at a time, so it cannot hit a race.`;
}

export interface PlanRow {
  to: string;
  input: string;
  from: { call: string; output: string; guess: boolean }[];
}

const field = (key: string) => key.slice(key.indexOf(":") + 1);

/** One row for each value a call needs, with every call that gives it. */
export function planRows(plan: Plan): PlanRow[] {
  const rows = new Map<string, PlanRow>();
  for (const e of plan.graph.edges) {
    const key = `${e.to} ${e.input}`;
    const row = rows.get(key) ?? { to: e.to, input: field(e.input), from: [] };
    row.from.push({ call: e.from, output: field(e.output), guess: e.how === "guess" });
    rows.set(key, row);
  }
  const order = new Map(plan.ops.map((o, i) => [o.id, i]));
  return [...rows.values()].sort((a, b) => (order.get(a.to) ?? 0) - (order.get(b.to) ?? 0));
}
