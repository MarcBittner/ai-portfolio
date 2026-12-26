import { type Doc, findPassage, lessonText, LINK, objectiveOf, parse, type Picture, PICTURE, plain, type Question, TO_CHECK } from "./parse";
import { passChance, type Shortcut, shortcuts } from "./shortcuts";
import { contentWords, normal, readingGrade, sentences, shared, support, wordCount } from "./words";

export interface Settings { cut: number; tries: number; showAnswers: boolean; perObjective: number }
export const DEFAULTS: Settings = { cut: 80, tries: 2, showAnswers: false, perObjective: 3 };
/** A shortcut may pass the check at most one time in twenty. */
export const RISK = 0.05;
export const MAX_CHARS = 60_000;

export type Rule = "shortcut" | "answers" | "key" | "passage" | "count" | "level" | "objective" | "objectives" | "options" | "answer" |
  "fact" | "read" | "alt" | "heading" | "link" | "video" | "rights" | "empty" | "noquiz" | "nolesson" | "reading" | "negative" | "privacy" | "unread" | "long";
export interface Finding {
  id: string; rule: Rule;
  /** "stop" holds the build, "look" is advice. */
  level: "stop" | "look";
  title: string; detail: string;
  question?: number; objective?: number; file?: string;
  /** The exact words in the draft that the finding is about. */
  quote?: string;
  line: number;
}
export interface Report {
  doc: Doc; settings: Settings; findings: Finding[]; stops: Finding[]; need: number; shortcuts: Shortcut[];
  learner: { perQuestion: number[]; sure: number; chance: number };
}

const HIGH = new Set(("analyze analyse apply appraise argue assess choose compare create critique decide defend demonstrate design determine develop evaluate " +
  "judge justify plan produce recommend revise select solve test use verify write").split(" "));
const FACT = /\d\s?(?:%|percent\b|per cent\b)|\b(?:1[5-9]|20)\d\d\b|\b\d+ (?:in|out of) (?:every )?\d+\b|\b(?:million|billion|trillion)\b|\b(?:stud(?:y|ies)|surveys?|research|researchers|scientists|experts)\b[^.]{0,60}\b(?:found|finds?|shows?|showed|says?|said|agree|proves?|proved|suggests?|reports?)\b|\baccording to\b/i;
const PRIVATE = /\b(?:sign up|register|create an? (?:\w+ )?account|log ?in|upload|paste|type|enter|share|give)\b[^.]{0,80}\b(?:your (?:full |real |own |home )?(?:name|address|photo|face|voice|school|phone|email|birthday|age)|account)\b/i;
const NEGATIVE = /\bNOT\b|\bEXCEPT\b|^which\b.{0,60}\b(?:is|are) not\b/;

export function needed(count: number, cut: number): number {
  return Math.max(1, Math.ceil((count * cut) / 100 - 1e-9));
}

/** True when an option other than the key fits the passage clearly better than the key does. */
export function betterOption(q: Question): number {
  if (q.answer < 0 || q.keyChecked || NEGATIVE.test(q.stem)) return -1;
  const fit = q.options.map((o) => support(o, q.passage));
  const best = fit.reduce((b, x, i) => (x > fit[b] ? i : b), 0);
  return best !== q.answer && fit[best] >= 0.5 && fit[best] - fit[q.answer] >= 0.34 ? best : -1;
}

export function highVerb(objective: string): string {
  const verb = objective.toLowerCase().replace(/^(the )?(students?|learners?|i|you)\b( will)?( be able to| can)?\s*/, "").match(/[a-z]+/)?.[0] ?? "";
  return HIGH.has(verb) ? verb : "";
}

/** A question with a case tells the student about a situation first, or puts them in one. */
export const hasCase = (stem: string) => sentences(stem).length > 1 || /\byou(r|'re)?\b/i.test(stem);

/** "taught" = the lesson says it, "missing" = the passage is not there, "off" = it is there but is about something else. */
export function passageState(doc: Doc, q: Question): "taught" | "none" | "missing" | "off" {
  if (!q.passage) return "none";
  if (!findPassage(doc, q.passage).length) return "missing";
  if (betterOption(q) >= 0) return "taught";
  const key = q.options[q.answer] ?? "";
  const said = `${q.stem} ${key}`;
  return q.keyChecked || (shared(key, q.passage) > 0 && shared(said, q.passage) >= Math.min(2, contentWords(said).size)) ? "taught" : "off";
}

function rights(doc: Doc, pic: Picture): { level: "stop" | "look"; detail: string } | null {
  const stop = (detail: string) => ({ level: "stop" as const, detail });
  const c = doc.credits.find((x) => x.file.toLowerCase() === pic.file.toLowerCase());
  if (!c) return stop("It has no line under Media, so nobody can tell who made it or whether the course may use it.");
  const blank = (s: string) => !s || /^(unknown|n\/a|none|-|\?)$/i.test(s);
  const all = `${c.source} ${c.licence}`;
  if (/\b(no|without) permission\b/i.test(all)) return stop("The credit line says there is no permission.");
  if (/made for this course|own work/i.test(all) || /\bpermission (of|from)\b/i.test(all)) return null;
  if (/\bcc0\b|public domain/i.test(c.licence)) return null;
  if (/\bcc[ -]by\b|creative commons/i.test(c.licence)) {
    const missing = [["title", c.title], ["creator", c.creator], ["source", c.source]].filter(([, v]) => blank(v)).map(([k]) => k);
    if (missing.length) return stop(`${c.licence} asks for a credit, and the ${missing.join(" and the ")} is missing.`);
    if (/-nd\b|no ?deriv/i.test(c.licence) && c.changed) return stop(`${c.licence} does not allow a changed copy, and this one is marked changed.`);
    if (/-nc\b|non-?commercial/i.test(c.licence)) return { level: "look", detail: `${c.licence} does not allow commercial use. Check that no paid course will reuse this lesson.` };
    return null;
  }
  if (/\b(ai|generated)\b/i.test(all)) return { level: "look", detail: "It was made with an AI tool. Check that the tool's terms allow use in a course, and say so in the caption." };
  if (/all rights reserved|copyright|©/i.test(c.licence)) return stop("All rights are reserved and no permission is noted. Ask the owner, or use another picture.");
  return stop(blank(c.licence) ? `The licence is unknown (source: ${c.source || "not given"}). Found online does not mean free to use.` : `“${c.licence}” is not a licence this check knows.`);
}

export function check(source: string, settings: Settings): Report {
  const doc = parse(source.slice(0, MAX_CHARS));
  const findings: Finding[] = [];
  const stop = (id: string, rule: Rule, line: number, title: string, detail: string, more: Partial<Finding> = {}) =>
    findings.push({ id, rule, level: "stop", title, detail, line, ...more });
  const look = (id: string, rule: Rule, line: number, title: string, detail: string, more: Partial<Finding> = {}) =>
    findings.push({ id, rule, level: "look", title, detail, line, ...more });

  const qs = doc.questions;
  const need = needed(qs.length, settings.cut);
  const ways = shortcuts(qs, need, settings.tries);
  const perQuestion = qs.map((q) =>
    q.answer < 0 ? 0 : passageState(doc, q) !== "taught" ? 1 / q.options.length : betterOption(q) >= 0 ? 0 : 1);
  const learner = { perQuestion, sure: perQuestion.filter((p) => p === 1).length, chance: passChance(perQuestion, need, settings.tries) };
  const done = () => ({ doc, settings, findings, stops: findings.filter((f) => f.level === "stop"), need, shortcuts: ways, learner });

  if (!source.trim()) {
    stop("empty", "empty", 0, "The draft is empty", "Paste a lesson with its questions, or reset the sample data.");
    return done();
  }

  if (source.length > MAX_CHARS) stop("long", "long", 0, "The draft is too long", `It has ${source.length.toLocaleString("en-US")} characters. Only the first ${MAX_CHARS.toLocaleString("en-US")} are read. Check one lesson at a time.`);
  if (!qs.length) stop("noquiz", "noquiz", 0, "No mastery check found", "Put the questions under a heading such as “## Mastery check”. Start each with “1.”, its answers with “A)”, and add “Answer: B”.");
  else {
    const passing = ways.filter((w) => w.chance > RISK);
    if (passing.length) {
      const w = passing.reduce((a, b) => (b.chance > a.chance || (b.chance === a.chance && b.expected > a.expected) ? b : a));
      stop("shortcut", "shortcut", qs[0].line, "A student can pass without opening the lesson",
        `“${w.name}” scores ${fmt(w.expected)} of ${qs.length} and passes ${percent(w.chance)} of the time.` + (passing.length > 1 ? ` ${passing.length} shortcuts are over the limit of 5%.` : " The limit is 5%."));
    }
    if (settings.showAnswers && settings.tries > 1)
      stop("answers", "answers", qs[0].line, "The second try gives the answers away", "Students see the right answers after the first try and get the same questions again.");
  }

  qs.forEach((q) => {
    const at = { question: q.n };
    const repeat = new Set(q.options.map(normal)).size < q.options.length;
    if (q.options.length < 2 || repeat)
      stop(`options:${q.n}`, "options", q.line, `Question ${q.n} ${repeat ? "has the same answer twice" : "needs at least two answers"}`, "A student cannot tell which one to choose.", at);
    if (q.answer < 0) {
      stop(`answer:${q.n}`, "answer", q.line, `Question ${q.n} has no key`, "Add a line “Answer: B” under its answers.", at);
      return;
    }
    const state = passageState(doc, q);
    const other = betterOption(q);
    if (state === "missing")
      stop(`passage:${q.n}`, "passage", q.line, `Question ${q.n} tests something the lesson never says`, `The draft quotes “${short(q.passage).replace(/[.]$/, "")}”. Those words are not in the lesson.`, { ...at, quote: q.passage });
    else if (state === "none")
      stop(`passage:${q.n}`, "passage", q.line, `Question ${q.n} names no passage`, "Nothing shows where the lesson teaches the answer.", at);
    else if (state === "off")
      stop(`passage:${q.n}`, "passage", q.line, `The passage for question ${q.n} is about something else`, `“${short(q.passage)}” shares almost no words with the question and its key.`, { ...at, quote: q.passage });
    else if (other >= 0)
      stop(`key:${q.n}`, "key", q.line, `Question ${q.n} has the wrong key`, `The key is ${"ABCDEFGH"[q.answer]}, but the passage backs ${"ABCDEFGH"[other]}: “${short(q.passage)}”`, { ...at, quote: q.passage });
    if (doc.objectives.length && !objectiveOf(doc, q))
      stop(`objective:${q.n}`, "objective", q.line, `Question ${q.n} is not tied to an objective`, "Add a line such as “Objective: 1”.", at);
    if (NEGATIVE.test(q.stem)) look(`negative:${q.n}`, "negative", q.line, `Question ${q.n} asks for what is not true`, "Students who know the answer misread these. The key is not checked against the passage here.", at);
  });

  if (!doc.objectives.length) stop("objectives", "objectives", 0, "No objectives found", "List them under “## Objectives”, one a line, starting with “1.” or “-”.");
  if (qs.length)
    for (const o of doc.objectives) {
      const own = qs.filter((q) => objectiveOf(doc, q) === o);
      const verb = highVerb(o.text);
      if (own.length < settings.perObjective)
        stop(`count:${o.n}`, "count", o.line, `Objective ${o.n} has ${own.length || "no"} question${own.length === 1 ? "" : "s"}, needs ${settings.perObjective}`, "Too few to say that a student has mastered it.", { objective: o.n });
      if (own.length && verb && !own.some((q) => hasCase(q.stem)))
        stop(`level:${o.n}`, "level", o.line, `Objective ${o.n} asks students to ${verb}, its questions only ask them to recall`, "Give at least one question a case: a situation first, then the question.", { objective: o.n });
    }

  if (!doc.lesson.some((b) => b.kind !== "heading")) stop("nolesson", "nolesson", 0, "No lesson text found", "The lesson is the text between the objectives and the questions.");
  let facts = 0, reads = 0, links = 0, heads = 0, videos = 0, privates = 0;
  let depth = 2;
  for (const b of doc.lesson) {
    if (b.kind === "heading") {
      if (b.level > depth + 1) stop(`heading:${++heads}`, "heading", b.line, `The heading “${short(b.raw)}” skips a level`, "A screen reader user moves by headings and will think a part is missing.", { quote: b.raw });
      depth = b.level;
      continue;
    }
    if (b.raw.includes(TO_CHECK)) stop(`read:${++reads}`, "read", b.line, "A new passage has not been read by a person", `“${short(plain(b.raw), 170)}”`, { quote: b.raw });
    for (const s of sentences(b.raw)) {
      const said = plain(s);
      if (FACT.test(said) && !/\(Source: [^()]+\)/.test(s)) stop(`fact:${++facts}`, "fact", b.line, "A figure or finding has no source", `“${short(said, 170)}”`, { quote: s });
      if (PRIVATE.test(said)) look(`privacy:${++privates}`, "privacy", b.line, "Students are asked to give personal details or open an account", `“${short(said)}” Check this against your rules for students' data.`, { quote: s });
    }
    const bare = b.raw.replace(PICTURE, " ").replace(/\(Source: [^()]*\)/g, " ");
    const texts = [...bare.matchAll(LINK)].map((m) => m[1].trim());
    const raws = bare.replace(LINK, " ").match(/https?:\/\/\S+/g) ?? [];
    for (const t of [...texts.filter((x) => /^(click here|here|link|this link|read more|more|this)?$/i.test(x) || /^https?:/i.test(x)), ...raws])
      stop(`link:${++links}`, "link", b.line, `The link “${short(t || "(empty)")}” does not say where it goes`, "Heard on its own by a screen reader user, it means nothing. Use the name of the page.", { quote: t });
    if (/youtu\.?be|vimeo\.com|\.mp4\b/i.test(bare) && !/\b(captions?|captioned|transcript)\b/i.test(bare))
      stop(`video:${++videos}`, "video", b.line, "A video with no word about captions", "Check that it has captions, then write “with captions” or link the transcript next to it.", { quote: b.raw });
  }
  const seen = new Set<string>();
  for (const p of doc.pictures) {
    if (seen.has(p.file)) continue;
    seen.add(p.file);
    if (!p.alt || /\.(png|jpe?g|gif|svg|webp)$/i.test(p.alt) || /^(image|picture|photo|diagram|chart|graphic)\s*\d*$/i.test(p.alt))
      stop(`alt:${p.file}`, "alt", p.line, `The picture ${p.file} has no description`, p.alt ? `Its alternative text is “${short(p.alt)}”, which tells a blind student nothing.` : "A blind student hears nothing here.", { file: p.file });
    const r = rights(doc, p);
    if (r) (r.level === "stop" ? stop : look)(`rights:${p.file}`, "rights", p.line, r.level === "stop" ? `No right to use ${p.file} is shown` : `Check the licence of ${p.file}`, r.detail, { file: p.file });
  }
  const level = readingGrade(doc.lesson.filter((b) => b.kind !== "heading").map((b) => plain(b.raw)).join(" "));
  if (doc.grade && level > doc.grade + 1) look("reading", "reading", 0, `The text reads at grade ${level.toFixed(1)}, the course is grade ${doc.grade}`, "Shorter sentences lower it most.");
  if (doc.unread.length) look("unread", "unread", doc.unread[0], `${doc.unread.length} line${doc.unread.length > 1 ? "s were" : " was"} not understood and will not be built`, `First one: line ${doc.unread[0] + 1}.`);
  return done();
}

export const fmt = (n: number) => (Math.abs(n - Math.round(n)) < 1e-9 ? String(Math.round(n)) : n.toFixed(1));
export function percent(p: number): string {
  if (p >= 1 - 1e-12) return "100%";
  if (p <= 0) return "0%";
  if (p < 0.01) return "under 1%";
  return p > 0.99 ? "over 99%" : `${Math.round(p * 100)}%`;
}
export function short(s: string, max = 110): string {
  return s.length > max ? `${s.slice(0, max - 1).trimEnd()}…` : s;
}
export { lessonText, wordCount };
