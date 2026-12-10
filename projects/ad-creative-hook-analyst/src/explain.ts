import { chat } from "./llm.ts";
import type { HookStat } from "./stats.ts";

export interface Explanation {
  text: string;
  advice: string;
  source: string;
  rejected: string;
}

export function factLines(stats: HookStat[]): string {
  return stats
    .map((s) =>
      s.verdict === "not enough data"
        ? `${s.label}: not enough data (${s.ads} ads, $${s.spend} spend).`
        : `${s.label}: ${s.verdict}. ROAS ${s.roas}, hook rate ${s.hookRate}%, click rate ${s.ctr}%, ${s.ads} ads.`,
    )
    .join("\n");
}

const numbers = (s: string) => (s.replace(/(\d),(?=\d{3})/g, "$1").match(/\d+(\.\d+)?/g) ?? []).map(Number);

/** Returns why the text cannot be shown, or "" if every number in it comes from the computed table. */
export function checkText(text: string, stats: HookStat[]): string {
  const allowed = new Set([3, ...numbers(factLines(stats))]);
  const invented = numbers(text).filter((n) => !allowed.has(n));
  if (invented.length) return `it states ${[...new Set(invented)].join(", ")}, which is not in the computed table`;
  for (const s of stats) {
    if (s.verdict === "winning") continue;
    const claim = new RegExp(`${s.label}[^.\\n]{0,30}\\b(is winning|wins|won|performs best|is the best)\\b`, "i");
    if (claim.test(text)) return `it calls "${s.label}" a winner, but the table says: ${s.verdict}`;
  }
  return "";
}

export function templateText(stats: HookStat[]): string {
  const pick = (v: HookStat["verdict"]) => stats.filter((s) => s.verdict === v);
  const parts: string[] = [];
  for (const s of pick("winning")) parts.push(`${s.label} hooks are winning: ROAS ${s.roas} with a ${s.hookRate}% hook rate across ${s.ads} ads.`);
  for (const s of pick("losing")) parts.push(`${s.label} hooks are losing: ROAS ${s.roas}, even with a ${s.ctr}% click rate.`);
  if (!parts.length) parts.push("No hook type is clearly ahead or behind yet.");
  for (const s of pick("not enough data")) parts.push(`${s.label} has only ${s.ads} ads, so no call yet.`);
  return parts.join(" ");
}

export function advicePrompt(stats: HookStat[], rules: string[]): string {
  const named = (v: HookStat["verdict"]) => stats.filter((s) => s.verdict === v).map((s) => s.label).join(", ") || "none";
  const memory = rules.length ? `\nTeam playbook: ${rules.join(" ")}` : "";
  return `Ads for an electrolyte drink. Opening styles that sell best: ${named("winning")}. Sell worst: ${named("losing")}.${memory}`;
}

export const ADVICE_SYSTEM =
  "You are a creative strategist. In two short sentences, say why the best openings likely work and one new ad to test next. Do not use any numbers.";

export async function explain(stats: HookStat[], rules: string[], visitor: string): Promise<Explanation> {
  const facts = templateText(stats);
  const reply = await chat(ADVICE_SYSTEM, advicePrompt(stats, rules), visitor, 80);
  if (!reply || reply.tier === "offline") return { text: facts, advice: "", source: "No model answered; the summary is written by code.", rejected: "" };
  const advice = reply.text.replace(/[^.!?]*$/, "").trim() || reply.text;
  const problem = checkText(advice, stats);
  if (problem) return { text: facts, advice: "", source: "The summary is written by code.", rejected: `Model draft rejected: ${problem}.` };
  return { text: facts, advice, source: `Summary written by code. Advice from the model (${reply.label}).`, rejected: "" };
}
