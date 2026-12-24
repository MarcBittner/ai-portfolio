// The escalation note. A model may write it; code checks every date, number and cut in it.
import { DECIDE_BY } from "./data.js";
import { type Forecast, forecast, platformDate, waitingPoints } from "./forecast.js";
import { MONTHS, longDate } from "./format.js";
import type { Milestone, Plan, Status } from "./types.js";

export interface Facts {
  team: string;
  milestone: string;
  date: string;
  status: Status;
  full: Forecast;
  now: Forecast;
  cuts: string[];
  changes: string;
  /** Set only while something in the plan waits on it. */
  platform?: { service: string; date: string; movedFrom?: string; points: number };
  decideBy: string;
}

export function facts(m: Milestone, plan: Plan): Facts {
  const cut = m.items.filter((i) => plan.changes.includes(i.id));
  const ready = platformDate(m, plan);
  const points = waitingPoints(m, plan);
  return {
    team: m.team,
    milestone: m.name,
    date: longDate(m.date),
    status: m.reported.status,
    full: forecast(m, { ...plan, changes: [] }),
    now: forecast(m, plan),
    cuts: cut.map((i) => (i.lean ? i.lean.name : i.name)),
    changes: cut.map((i) => (i.lean ? `replace "${i.name}" with "${i.lean.name}"` : `defer "${i.name}"`)).join("; "),
    platform: m.platform && ready && points
      ? { service: m.platform.service, date: longDate(ready), movedFrom: plan.platformSlipped ? longDate(m.platform.promised) : undefined, points }
      : undefined,
    decideBy: longDate(DECIDE_BY),
  };
}

const decision = (f: Facts) => {
  if (f.now.verdict === "on_track" && !f.cuts.length) return "";
  const ask = f.now.verdict !== "on_track" ? `cut ${f.cuts.length ? "more " : ""}scope or move the date` : "accept this scope";
  return `${ask}${f.platform ? " and hold the Platform date" : ""}`;
};

export function template(f: Facts): string {
  const runs = (x: Forecast) => `${x.chance} of 100 simulated runs make the date, and 85 of 100 are ready by ${longDate(x.p85)}`;
  return [
    `${f.team}: "${f.milestone}", ${f.date}.`,
    `The team reports ${f.status}. At full scope, ${runs(f.full)}.`,
    f.cuts.length ? `Proposed scope: ${f.changes}.` : "",
    f.cuts.length ? `With that scope, ${runs(f.now)}.` : "",
    f.platform ? `Risk: ${f.platform.service} is due ${f.platform.date}${f.platform.movedFrom ? `, moved from ${f.platform.movedFrom}` : ""}. ${f.platform.points} points wait on it.` : "",
    decision(f) ? `Decision needed by ${f.decideBy}: ${decision(f)}.` : "No decision needed.",
  ].filter(Boolean).join("\n");
}

const MONTH = `(${MONTHS.map((m) => `${m.slice(0, 3)}(?:${m.slice(3)})?`).join("|")})\\.?`;
const DAY = "(\\d{1,2})(?:st|nd|rd|th)?";
const DATE = new RegExp(`\\b(?:${MONTH} ${DAY}(?:,? (\\d{4}))?|${DAY} (?:of )?${MONTH}(?:,? (\\d{4}))?|(\\d{4})-(\\d{2})-(\\d{2}))\\b`, "gi");
const NUMBER = /\d+(?:[.,]\d+)*/g;
const NUMBER_WORD = /\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|hundreds?|thousands?|millions?|billions?|dozens?|half|third|quarter|double|twice|triple)\b/i;

/** The dates in a text as "month-day" and year, whatever way they are written, and the text without them. */
function dates(text: string) {
  const found: { as: string; day: string; year?: string }[] = [];
  const rest = text.replace(DATE, (as, m1, d1, y1, d2, m2, y2, y3, m3, d3) => {
    const month = m3 ? Number(m3) : MONTHS.findIndex((m) => m.slice(0, 3).toLowerCase() === (m1 ?? m2).slice(0, 3).toLowerCase()) + 1;
    found.push({ as, day: `${month}-${Number(d1 ?? d2 ?? d3)}`, year: y1 ?? y2 ?? y3 });
    return " ";
  });
  return { found, rest };
}

/** Why the text cannot be shown, or "" when its dates, numbers and cuts match the facts. */
export function problem(text: string, f: Facts): string {
  const low = text.toLowerCase();
  const known = template(f);
  const needed = [f.date, longDate(f.now.p85), ...(decision(f) ? [f.decideBy] : []), ...(f.platform ? [f.platform.date] : []), ...f.cuts];
  const left = needed.filter((n) => !low.includes(n.toLowerCase()));
  if (left.length) return `it left out ${left.join(", ")}`;
  const [mine, real] = [dates(text), dates(known)];
  const badDate = mine.found.find((d) => !real.found.some((k) => k.day === d.day && (!d.year || k.year === d.year)));
  if (badDate) return `it gave a date that is not in the records: ${badDate.as}`;
  const numbers = new Set(real.rest.match(NUMBER));
  const bad = (mine.rest.match(NUMBER) ?? []).find((n) => !numbers.has(n)) ?? mine.rest.match(NUMBER_WORD)?.[0];
  if (bad) return `it gave a number that is not in the records: ${bad}`;
  if (f.now.verdict !== "on_track" && /\bon track\b/i.test(text)) return "it called a late plan on track";
  return "";
}

export type Model = (f: Facts) => Promise<string>;
export interface Note { source: "model" | "rules"; text: string; checked: string }

export async function writeNote(f: Facts, model?: Model): Promise<Note> {
  let reason = "No language model is connected to this demo.";
  if (model) {
    try {
      const text = (await model(f)).trim();
      const why = problem(text, f);
      if (!why) return { source: "model", text, checked: "Code checked it: the dates, numbers and cuts match the records." };
      reason = `A language model wrote a draft. Code rejected it because ${why}.`;
    } catch {
      reason = "The language model did not answer.";
    }
  }
  return { source: "rules", text: template(f), checked: reason };
}

export function gateway(base: string, timeoutMs = 10_000): Model {
  return async (f) => {
    const res = await fetch(`${base.replace(/\/+$/, "")}/v1/chat/completions`, {
      method: "POST",
      signal: AbortSignal.timeout(timeoutMs),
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
