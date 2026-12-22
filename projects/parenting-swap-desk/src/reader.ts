import { TODAY, addDays, weekday, type Calendar, type Parent } from "./family.js";

export type Reason = "work trip" | "work shift" | "medical appointment" | "family event" | "travel problem" | "";
export interface Reading {
  give: string | null;
  take: string | null;
  reason: Reason;
}

export const REASONS: [Reason, RegExp][] = [
  ["work trip", /work trip|conference|offsite|off-site|flying out|out of town for work/i],
  ["work shift", /shift|on call|on-call|overtime|working late|work late/i],
  ["medical appointment", /surgery|doctor|medical|procedure|physio|hospital/i],
  ["family event", /wedding|funeral|reunion|grandma|grandpa|cousin|anniversary/i],
  ["travel problem", /car (is|broke)|flight (got )?(cancel|delay)|train strike/i],
];

const BLAME =
  /you always|you never|as usual|once again|yet again|your fault|you forgot|you were late|unlike you|some of us|don't bother|for once|be a parent|typical|ridiculous|selfish|irresponsible|whatever/gi;

export function blame(text: string): string[] {
  return [...new Set((text.replace(/’/g, "'").match(BLAME) ?? []).map((m) => m.toLowerCase()))];
}

const DAY_NAMES = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const DATE =
  /\b(?:(?:(?:next|this)\s+)?(?:sun|mon|tues|wednes|thurs|fri|satur)day(?:\s+the\s+\d{1,2}(?:st|nd|rd|th))?|(?:jan(?:uary)?|feb(?:ruary)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?|\d{1,2}\/\d{1,2}|the\s+\d{1,2}(?:st|nd|rd|th)|tomorrow)\b/gi;

function iso(month: number, day: number): string {
  const year = month === 12 ? 2026 : 2027;
  return `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

export function resolve(phrase: string): string {
  const p = phrase.toLowerCase();
  const named = /^(jan|feb)[a-z]*\.?\s+(\d+)/.exec(p);
  if (named) return iso(MONTHS.indexOf(named[1]) + 1, Number(named[2]));
  const slash = /^(\d+)\/(\d+)/.exec(p);
  if (slash) return iso(Number(slash[1]), Number(slash[2]));
  const nth = /the\s+(\d+)/.exec(p);
  if (nth) return iso(1, Number(nth[1]));
  if (p === "tomorrow") return addDays(TODAY, 1);
  const day = DAY_NAMES.findIndex((d) => p.replace(/^(next|this)\s+/, "").startsWith(d));
  const ahead = (day - weekday(TODAY) + 7) % 7 || 7;
  return addDays(TODAY, p.startsWith("next") ? ahead + 7 : ahead);
}

export function mentions(message: string): { date: string; index: number }[] {
  return [...message.matchAll(DATE)].map((m) => ({ date: resolve(m[0]), index: m.index }));
}

export function reasonOf(message: string): Reason {
  return REASONS.find(([, re]) => re.test(message))?.[0] ?? "";
}

/** First prototype: trusts word order. Kept so the release check has something to fail. */
export function prototypeReader(message: string): Reading {
  const found = mentions(message);
  return { give: found[0]?.date ?? null, take: found[1]?.date ?? null, reason: reasonOf(message) };
}

const OFFER = /\b(i'?ll|i will|i can|i could|let me|happy to)\s+(take|have|keep|do|pick)|in exchange|in return|instead|make[- ]?up|you can have mine/i;
const ASK = /\b(can|could|would|will) you\b|\bi (can't|cannot|won't)\b|\bneed you\b|\byou take\b|\bcover\b|\bi have\b|\bi'm\b/i;
const HISTORY = /\b(you (were|didn't|forgot|missed|cancelled|canceled|bailed)|last (week|time|month))\b/i;

export function currentReader(message: string, cal: Calendar, asker: Parent = "dana"): Reading {
  const text = message.replace(/’/g, "'");
  let give: string | null = null;
  let take: string | null = null;
  const unsure: string[] = [];
  const swap = /\b(?:swap|trade|switch)\b/i.test(text);
  // A clause is one request or offer: sentence breaks, "but", and "and/so I ..." separate them.
  for (const clause of text.split(/(?<=[?!;])\s+|(?<=\.)\s+(?=[A-Z])|\bbut\b|(?=\b(?:and|so) (?:i|in)\b)|\bif (?=you)/i)) {
    if (HISTORY.test(clause)) continue;
    const found = mentions(clause).map((m) => m.date).filter((d) => d in cal);
    const pair = swap && found.length === 2 && /\bfor\b/i.test(clause);
    for (const [i, date] of found.entries()) {
      if (pair) {
        if (i === 0) give ??= date;
        else take ??= date;
      } else if (OFFER.test(clause) && cal[date] !== asker) take ??= date;
      else if (ASK.test(clause) && cal[date] === asker) give ??= date;
      else unsure.push(date);
    }
  }
  for (const date of unsure) {
    if (date === give || date === take) continue;
    if (cal[date] === asker) give ??= date;
    else take ??= date;
  }
  return { give, take, reason: reasonOf(text) };
}
