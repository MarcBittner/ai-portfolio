// The escalation note. A model may write it; code checks every date, number and cut in it.
import { DECIDE_BY } from "./data.js";
import { forecast, platformDate } from "./forecast.js";
import { longDate } from "./format.js";
import type { Milestone, Plan, Verdict } from "./types.js";

export interface Facts {
  team: string;
  milestone: string;
  date: string;
  said: string;
  unchanged: string;
  planned: string;
  chance: number;
  verdict: Verdict;
  cuts: string[];
  changes: string;
  platform?: { service: string; date: string };
  decideBy: string;
}

export function facts(m: Milestone, plan: Plan): Facts {
  const now = forecast(m, plan);
  const ready = platformDate(m, plan);
  const cut = m.items.filter((i) => plan.changes.includes(i.id));
  return {
    team: m.team,
    milestone: m.name,
    date: longDate(m.date),
    said: m.reported.status,
    unchanged: longDate(forecast(m, { ...plan, changes: [] }).p85),
    planned: longDate(now.p85),
    chance: now.chance,
    verdict: now.verdict,
    cuts: cut.map((i) => (i.lean ? i.lean.name : i.name)),
    changes: cut.map((i) => (i.lean ? `replace "${i.name}" with "${i.lean.name}"` : `defer "${i.name}"`)).join("; "),
    platform: m.platform && ready ? { service: m.platform.service, date: longDate(ready) } : undefined,
    decideBy: longDate(DECIDE_BY),
  };
}

export function template(f: Facts): string {
  const outlook = f.verdict === "on_track"
    ? `With the plan below we expect to be ready by ${f.planned} (${f.chance} of 100 simulated runs make the date).`
    : `As planned today we would be ready by ${f.planned}, after the date (${f.chance} of 100 simulated runs make it).`;
  const change = f.cuts.length
    ? `The plan for this release: ${f.changes}.`
    : "No scope has been cut yet.";
  return [
    `${f.team}: "${f.milestone}", ${f.date}.`,
    `Reported ${f.said}. At the current scope and pace the team would be ready by ${f.unchanged}.`,
    outlook,
    change,
    f.platform ? `Risk: ${f.platform.service} is due ${f.platform.date}.` : "",
    `Decision needed by ${f.decideBy}: ${f.cuts.length ? "accept this scope" : "cut scope or move the date"}${f.platform ? " and hold the Platform date" : ""}.`,
  ].filter(Boolean).join("\n");
}

const DATE = /\b\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December)(?: \d{4})?\b/g;
const NUMBER = /\d+(?:[.,]\d+)*/g;

/** Why the text cannot be sent, or "" when every claim in it matches the facts. */
export function problem(text: string, f: Facts): string {
  const low = text.toLowerCase();
  const needed = [f.date, f.planned, f.decideBy, ...(f.platform ? [f.platform.date] : []), ...f.cuts];
  const left = needed.filter((n) => !low.includes(n.toLowerCase()));
  if (left.length) return `it left out: ${left.join(", ")}`;
  const known = template(f);
  const dates = new Set(known.match(DATE));
  const badDate = (text.match(DATE) ?? []).find((d) => !dates.has(d) && ![...dates].some((k) => k.startsWith(`${d} `)));
  if (badDate) return `it gave a date that is not in the records: ${badDate}`;
  const numbers = new Set(known.match(NUMBER));
  const bad = (text.match(NUMBER) ?? []).find((n) => !numbers.has(n));
  if (bad) return `it gave a number that is not in the records: ${bad}`;
  if (f.verdict !== "on_track" && /\bon track\b/i.test(text)) return "it called a late plan on track";
  return "";
}

export type Model = (f: Facts) => Promise<string>;
export interface Note { source: "model" | "rules"; text: string; checked: string }

export async function writeNote(f: Facts, model?: Model): Promise<Note> {
  let reason = "No model is configured.";
  if (model) {
    try {
      const text = (await model(f)).trim();
      const why = problem(text, f);
      if (!why) return { source: "model", text, checked: "Dates, numbers and cuts match the records." };
      reason = `The model's draft was rejected: ${why}.`;
    } catch {
      reason = "The model did not answer.";
    }
  }
  return { source: "rules", text: template(f), checked: reason };
}

export function gateway(base: string): Model {
  return async (f) => {
    const res = await fetch(`${base.replace(/\/+$/, "")}/v1/chat/completions`, {
      method: "POST",
      signal: AbortSignal.timeout(20_000),
      headers: {
        "content-type": "application/json",
        ...(process.env.LLM_GATEWAY_KEY ? { authorization: `Bearer ${process.env.LLM_GATEWAY_KEY}` } : {}),
      },
      body: JSON.stringify({
        model: process.env.LLM_MODEL || "default",
        max_tokens: 350,
        messages: [
          {
            role: "system",
            content: "Rewrite this engineering escalation for an executive in under 120 words. Keep every date and item name exactly as written. Add no numbers, dates or facts.",
          },
          { role: "user", content: template(f) },
        ],
      }),
    });
    if (!res.ok) throw new Error(`gateway ${res.status}`);
    const body = await res.json() as { x_tier?: string; choices: { message: { content: string } }[] };
    if (body.x_tier === "offline") throw new Error("no model available");
    return body.choices[0].message.content;
  };
}
