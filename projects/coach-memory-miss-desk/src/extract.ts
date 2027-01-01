import type { Kind } from "./types.ts";

// Subjects the coach keeps apart. A note belongs to one subject; a message may raise several.
export const TOPICS: Record<string, RegExp> = {
  partner: /\b(business partners?|co-?founders?)\b/gi,
  job: /\b(jobs?|employer|boss|salary|office work|corporate)\b/gi,
  launch: /\b(launch(es|ing|ed)?|go live)\b/gi,
  content: /\b(podcasts?|episodes?|newsletters?|youtube)\b/gi,
  book: /\b(books?|manuscript|chapters?|publisher)\b/gi,
  team: /\b(team|hir(e|es|ed|ing)|assistants?|employees?|staff)\b/gi,
  pricing: /\b(pric(e|es|ing)|charg(e|es|ing)|fees?|discounts?)\b/gi,
  money: /\b(revenue|income|debts?|loans?|savings|cash|investors?|funding)\b/gi,
  marriage: /\b(wife|husband|spouse|marriage|married|divorced?|separated|anniversary)\b/gi,
  children: /\b(sons?|daughters?|kids?|child|children|baby|school run)\b/gi,
  parents: /\b(father|mother|dad|mom|mum|parents)\b/gi,
  drinking: /\b(sober|alcohol|drinks?|drinking|wine|winery|beers?|champagne|cocktails?)\b/gi,
  sleep: /\b(sleep|sleeping|slept|insomnia|bedtime)\b/gi,
  training: /\b(running|marathon|gym|workouts?|knee|race|training plan|5k|10k)\b/gi,
  food: /\b(allergic|allergy|peanuts?|shellfish|diet|vegan|vegetarian|meals?)\b/gi,
  home: /\b(live in|living in|moved to|moving to|move to|relocat\w+|new house|apartment)\b/gi,
  stage: /\b(stage|keynote|speech|public speaking|audience)\b/gi,
  mind: /\b(panic attacks?|anxiety|therapy|therapist|burnout)\b/gi,
  mornings: /\b(mornings?|meditat\w+|journal\w*)\b/gi,
};

const LIMIT = /\b(don['’]?t|do not|stop|never|rather not|rather you didn['’]?t|not ready to)\b[^.!?]{0,30}\b(bring(ing)? up|bring(ing)? (him|her|it|that|this|them|my)|mention(ing)?|ask(ing)? (me )?about|rais(e|ing)|talk(ing)? about|discuss(ing)?)\b/i;
const HEALTH = /\b(sober|in recovery|allergic|surgery|injur(y|ed)|diagnos\w+|pregnant|medication|panic attacks?|heart condition|doctor (said|told))\b/i;
const PROMISE = /\b(I['’]ll|I will|I commit|I promise|I am going to|I['’]m going to)\b/i;
const GOAL = /\b(goals?|I want to|I['’]m aiming|I am aiming|my target|I dream of)\b/i;
const CHANGE = /\b(no longer|any ?more|quit|left|sold|split|separated|called off|calling off|cancell?ed|moved|switched|changed|replaced|instead of|dropped|gave up|given up|stopped|ended|closed down|shut down)\b/i;
const ABOUT_ME = /\b(I|my|me|we|our|us|I['’](m|ve|ll|d))\b/i;

function hits(text: string): { topic: string; count: number; at: number }[] {
  const out = [];
  for (const [topic, re] of Object.entries(TOPICS)) {
    const found = [...text.matchAll(re)];
    if (found.length) out.push({ topic, count: found.length, at: found[0]!.index });
  }
  return out.sort((a, b) => b.count - a.count || a.at - b.at);
}

export const messageTopics = (text: string): string[] => hits(text).map((h) => h.topic);

/** Reads one sentence of a member: what kind of note it is, its subject, and whether it says something changed. */
export function classify(text: string): { kind: Kind | null; topic: string | null; changes: boolean } {
  const topic = hits(text)[0]?.topic ?? null;
  const question = text.trim().endsWith("?");
  let kind: Kind | null = null;
  if (!question && topic && LIMIT.test(text)) kind = "limit";
  else if (!question && ABOUT_ME.test(text)) {
    if (HEALTH.test(text)) kind = "health";
    else if (PROMISE.test(text)) kind = "promise";
    else if (/\bgoals?\b/i.test(text) || (GOAL.test(text) && !CHANGE.test(text))) kind = "goal";
    else if (topic) kind = "fact";
  }
  return { kind, topic, changes: kind !== null && kind !== "limit" && CHANGE.test(text) };
}

// Four characters a token is the usual estimate for English. The date in front of each note is counted.
export const tokensOf = (text: string): number => Math.ceil((text.length + 14) / 4);
