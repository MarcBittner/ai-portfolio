import { check, passageState, type Settings } from "./check";
import { addPassage, replaceQuestion } from "./fixes";
import { findPassage, LETTERS, parse, type Question } from "./parse";
import { absolutePicks, echoPicks, longestPicks } from "./shortcuts";
import { normal, sentences, support, wordCount } from "./words";

export interface Judged { text: string | null; faults: string[]; passed: string[] }

const refuse = (...faults: string[]): Judged => ({ text: null, faults, passed: [] });
const line = (s: unknown, max: number) => (typeof s === "string" ? s.replace(/\s+/g, " ").trim().slice(0, max) : "");

function newStops(before: string, after: string, settings: Settings, but: string): string[] {
  const had = new Set(check(before, settings).stops.map((f) => f.id));
  return check(after, settings).stops.filter((f) => !had.has(f.id) && f.rule !== but).map((f) => f.title);
}

/** Holds a rewritten question against the lesson. Nothing the model says about its own work is used. */
export function judgeQuestion(source: string, n: number, reply: string, settings: Settings): Judged {
  const doc = parse(source);
  const old = doc.questions.find((q) => q.n === n);
  if (!old) return refuse(`There is no question ${n}`);
  let said: Record<string, unknown>;
  try {
    said = JSON.parse(reply.slice(reply.indexOf("{"), reply.lastIndexOf("}") + 1));
  } catch {
    return refuse("The reply is not in the form asked for");
  }
  const options = Array.isArray(said.options) ? said.options.map((o) => line(o, 300).replace(/^\(?[A-H][.):]\s+/, "")) : [];
  const stem = line(said.stem, 600);
  const answer = LETTERS.indexOf(line(said.answer, 3).replace(/[^A-H]/g, "") || "?");
  if (!stem || options.some((o) => !o)) return refuse("The question or an answer is empty");
  if (options.length < 3 || options.length > 6) return refuse(`It has ${options.length} answers, needs three to six`);
  if (answer < 0 || answer >= options.length) return refuse("The key names no answer");
  const q: Question = { ...old, stem, options, answer, keyChecked: false, passage: line(said.passage, 500).replace(/^["“”]|["“”]$/g, ""), why: line(said.why, 400) };

  const faults: string[] = [];
  const only = (picks: number[]) => picks.length === 1 && picks[0] === answer;
  if (new Set(options.map(normal)).size < options.length) faults.push("The same answer stands there twice");
  if (!q.passage || !findPassage(doc, q.passage).length) faults.push("It quotes a passage that is not in the lesson");
  else if (passageState(doc, q) === "off") faults.push("The passage it quotes is about something else");
  if (only(longestPicks(q))) faults.push("The key is again the longest answer");
  if (only(echoPicks(q))) faults.push("The key repeats the words of the question");
  if (only(absolutePicks(q))) faults.push("Dropping absolute words leaves only the key");
  if (faults.length) return refuse(...faults);
  const text = replaceQuestion(doc.text, q);
  const made = newStops(doc.text, text, settings, "");
  if (made.length) return refuse(...made);
  return { text, faults: [], passed: ["its passage is in the lesson", "the key does not stand out by length, echo or absolute words", "it adds no new stop"] };
}

/** Holds a drafted passage against the question it is for. Whether it is true stays with a person. */
export function judgePassage(source: string, n: number, reply: string, settings: Settings): Judged {
  const doc = parse(source);
  const q = doc.questions.find((x) => x.n === n);
  if (!q || q.answer < 0) return refuse(`Question ${n} has no key to teach`);
  const body = line(reply.replace(/^\s*```\w*|```\s*$/g, ""), 1500).replace(/^["“]|["”]$/g, "");
  const known = `${q.stem} ${q.options[q.answer]} ${q.why} ${doc.lesson.map((b) => b.raw).join(" ")}`;
  const faults: string[] = [];
  const words = wordCount(body);
  if (words < 12 || words > 110) faults.push(`It has ${words} words, needs 12 to 110`);
  const fresh = (body.match(/\d+(?:[.,]\d+)*/g) ?? []).filter((x) => !known.includes(x));
  if (fresh.length) faults.push(`It brings in a figure that is not in the draft: ${fresh.join(", ")}`);
  if (/[#|<>]|\]\(|https?:/.test(body)) faults.push("It holds markup or a link");
  if (Math.max(0, ...sentences(body).map((s) => support(q.options[q.answer], s))) < 0.4) faults.push("No sentence of it teaches the key");
  if (faults.length) return refuse(...faults);
  const text = addPassage(doc.text, n, body);
  const made = newStops(doc.text, text, settings, "read");
  if (made.length) return refuse(...made);
  return { text, faults: [], passed: ["one sentence covers the key", "no new figure", "it adds no new stop"] };
}
