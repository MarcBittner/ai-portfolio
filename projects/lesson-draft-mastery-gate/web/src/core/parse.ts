import { normal } from "./words";

export interface Objective { n: number; text: string; code: string; line: number }
export interface Block { kind: "heading" | "para" | "item" | "quote" | "row"; level: number; raw: string; line: number; end: number }
export interface Picture { file: string; path: string; alt: string; line: number }
export interface Credit { file: string; title: string; creator: string; source: string; licence: string; changed: boolean; line: number }
export interface Question {
  n: number; stem: string; options: string[];
  /** Position of the marked key, or -1. */
  answer: number;
  objective: string; passage: string; why: string; keyChecked: boolean;
  line: number; end: number;
}
export interface Doc {
  title: string; grade: number | null; objectives: Objective[]; lesson: Block[]; pictures: Picture[]; credits: Credit[];
  questions: Question[]; unread: number[]; text: string;
}

export const LETTERS = "ABCDEFGH";
export const PICTURE = /!\[([^\[\]]*)\]\(([^()\s]*)(?:\s+"[^"]*")?\)/g;
export const LINK = /(?<!!)\[([^\[\]]*)\]\(([^()\s]*)\)/g;
export const TO_CHECK = "[to check]";

const SECTIONS: [string, RegExp][] = [
  ["objectives", /^(learning |lesson |course )?(objectives?|outcomes?|goals|standards)$/i],
  ["quiz", /^(the )?(mastery check|(lesson |final |mastery )?quiz|assessment|check for understanding|knowledge check|exit ticket|(quiz |multiple[- ]choice )?questions)( questions)?$/i],
  ["media", /^(media|media credits|image credits|picture credits|credits|attributions?)$/i],
  ["key", /^answer key$/i],
  ["lesson", /^(lesson|lesson content|content)$/i],
];

function sectionOf(line: string): string | null {
  const m = /^#{1,6}\s+(.*)$/.exec(line) ?? /^\*\*([^*]+)\*\*:?$/.exec(line) ?? /^([A-Za-z][A-Za-z -]{3,40}):$/.exec(line);
  if (!m) return null;
  const name = m[1].replace(/\*\*/g, "").replace(/\s*(\([^()]*\)|:.*)?\s*$/, "").trim();
  return SECTIONS.find(([, rx]) => rx.test(name))?.[0] ?? null;
}

/** Marks taken out: pictures, link targets, bold, the source notes and the "to check" tag. */
export function plain(raw: string): string {
  return raw.replace(PICTURE, " ").replace(LINK, "$1").replace(/\s*\(Source: [^()]*\)/g, "").replaceAll(TO_CHECK, "")
    .replace(/\*\*|__|`/g, "").replace(/(^|\s)[*_](\S)/g, "$1$2").replace(/(\S)[*_](?=\s|[.,;:!?]|$)/g, "$1").replace(/\s+/g, " ").trim();
}

export function lessonText(doc: Doc): string {
  return doc.lesson.map((b) => plain(b.raw)).join(" ");
}

/** The blocks of the lesson that hold a passage, by position. Empty when the lesson does not say it. */
export function findPassage(doc: Doc, passage: string): number[] {
  const want = normal(plain(passage)).replace(/^["']|["']$/g, "").replace(/[.,;:]$/, "");
  if (want.length < 3) return [];
  return doc.lesson.flatMap((b, i) => (b.kind !== "heading" && normal(plain(b.raw)).includes(want) ? [i] : []));
}

/** A line drawn between two parts, as in "---". */
const RULE = /^([-*_])(?:\s*\1){2,}$/;
const clean = (s: string) => s.replace(/\*\*|__/g, "").trim();
const unquote = (s: string) => s.trim().replace(/^["“](.*)["”]$/s, "$1");

export function parse(source: string): Doc {
  const text = source.replace(/\r\n?/g, "\n");
  const doc: Doc = { title: "", grade: null, objectives: [], lesson: [], pictures: [], credits: [], questions: [], unread: [], text };
  let section = "lesson";
  let q: Question | null = null;
  let last: "stem" | "option" | "passage" | "why" | "" = "";
  let open: Block | null = null;
  let gap = true;
  const keys = new Map<number, string>();
  const marks = new Map<Question, string>();

  text.split("\n").forEach((rawLine, line) => {
    const s = rawLine.trim();
    if (!s || RULE.test(s)) { open = null; gap = true; return; }
    const afterGap = gap;
    gap = false;
    const heading = /^(#{1,6})\s+(.*)$/.exec(s);
    const h1 = heading?.[1].length === 1 || (!heading && !doc.title && line < 3 && /^\*\*[^*]+\*\*$|^(title|lesson):\s*\S/i.test(s) && !sectionOf(s));
    if (h1 && !doc.title && !sectionOf(s)) { doc.title = clean(s.replace(/^#\s+/, "")).replace(/^(title|lesson):\s*/i, ""); return; }
    const grade = /^\**grades?(?: level)?\**\s*:\**\s*(\d{1,2})\b/i.exec(s);
    if (grade && section === "lesson" && doc.grade === null) { doc.grade = Number(grade[1]); return; }
    const found = sectionOf(s);
    if (found) { section = found; q = null; open = null; return; }

    const asked = heading && /^q(?:uestion)?\s*\d/i.test(clean(heading[2]));
    if (heading && !asked && section !== "lesson" && !(section === "quiz" && heading[1].length > 2)) { section = "lesson"; q = null; }

    if (section === "objectives") {
      const m = /^(?:[-*•]|(\d+)[.)])\s+(.*)$/.exec(s);
      if (!m) { if (!s.endsWith(":")) doc.unread.push(line); return; }
      const code = /\s*\[([^\[\]]+)\]\s*$/.exec(m[2]);
      doc.objectives.push({ n: doc.objectives.length + 1, text: clean(code ? m[2].slice(0, code.index) : m[2]), code: code?.[1] ?? "", line });
    } else if (section === "media") {
      const f = s.replace(/^[-*•]\s+/, "").split("|").map((x) => x.trim());
      if (f.length < 2) { doc.unread.push(line); return; }
      doc.credits.push({ file: base(f[0]), title: f[1] ?? "", creator: f[2] ?? "", source: f[3] ?? "", licence: f[4] ?? "",
        changed: f.slice(5).some((x) => /^changed\b/i.test(x)), line });
    } else if (section === "key") {
      for (const m of s.matchAll(/(\d{1,3})\s*[.):-]?\s*\(?([A-Ha-h])\b/g)) keys.set(Number(m[1]), m[2].toUpperCase());
    } else if (section === "quiz") {
      const c = clean(asked ? heading![2] : s);
      const start = /^q(?:uestion)?\s*(\d{1,3})\s*[:.)-]?\s*(.*)$/i.exec(c) ?? /^(\d{1,3})[.):]\s+(.+)$/.exec(c);
      const option = /^(?:[-*•]\s+)?(\*?)\(?([A-Ha-h])[.):]\s*(.+)$/.exec(c);
      const field = /^(correct answer|answer|key checked|objective|standard|passage|evidence|from the lesson|why|explanation|rationale|feedback)\s*[:=]\s*(.*)$/i
        .exec(c.replace(/^\*([a-z ]+)(?::\*|\*:)/i, "$1:").replace(/^\*([a-z ]+:[^*]*)\*$/i, "$1"));
      if (start) {
        q = { n: Number(start[1]), stem: start[2], options: [], answer: -1, objective: "", passage: "", why: "", keyChecked: false, line, end: line };
        doc.questions.push(q);
        last = "stem";
        return;
      }
      if (!q) { doc.unread.push(line); return; }
      if (option && !field && LETTERS.indexOf(option[2].toUpperCase()) === q.options.length) {
        const said = option[3].replace(/\s*(\((correct|correct answer)\)|✓|✔|✅)\s*$/i, "");
        if (option[1] || said !== option[3]) q.answer = q.options.length;
        q.options.push(said.trim());
        last = "option";
      } else if (field) {
        const [, name, value] = field;
        last = "";
        if (/answer$/i.test(name)) marks.set(q, value);
        else if (/^key/i.test(name)) q.keyChecked = /^y/i.test(value);
        else if (/^(objective|standard)/i.test(name)) q.objective = value.trim();
        else if (/^(passage|evidence|from)/i.test(name)) { q.passage = value; last = "passage"; }
        else { q.why = value.trim(); last = "why"; }
      } else if (last && (!afterGap || (last === "stem" && !q.options.length))) {
        if (last === "option") q.options[q.options.length - 1] += " " + c;
        else q[last] = `${q[last]} ${c}`.trim();
      } else { doc.unread.push(line); return; }
      q.end = line;
    } else {
      if (heading) { doc.lesson.push({ kind: "heading", level: heading[1].length, raw: clean(heading[2]), line, end: line }); open = null; return; }
      const item = /^(?:[-*•]|\d+[.)])\s+(.*)$/.exec(s);
      const kind = item ? "item" : s.startsWith(">") ? "quote" : s.startsWith("|") ? "row" : "para";
      const raw = item ? item[1] : kind === "quote" ? s.replace(/^>\s*/, "") : s;
      if (open && kind === "para") { (open as Block).raw += " " + raw; (open as Block).end = line; }
      else { open = { kind, level: 0, raw, line, end: line }; doc.lesson.push(open); }
      if (kind === "row") open = null;
      for (const m of raw.matchAll(PICTURE)) doc.pictures.push({ alt: m[1].trim(), path: m[2], file: base(m[2]), line });
    }
  });

  for (const x of doc.questions) {
    const said = marks.get(x) ?? keys.get(x.n) ?? "";
    const letter = /^\(?([A-Ha-h])(?:[.):]|\s*$|\s+[-(])/.exec(said.trim());
    if (letter) x.answer = LETTERS.indexOf(letter[1].toUpperCase());
    else if (said) x.answer = x.options.findIndex((o) => normal(o) === normal(said));
    if (x.answer >= x.options.length) x.answer = -1;
    x.passage = unquote(x.passage);
  }
  // Numbers that repeat or are missing cannot name a question, so position does.
  if (new Set(doc.questions.map((x) => x.n)).size !== doc.questions.length) doc.questions.forEach((x, i) => (x.n = i + 1));
  doc.title ||= "Untitled lesson";
  return doc;
}

export function base(path: string): string {
  return path.split(/[?#]/)[0].split("/").pop() ?? path;
}

export function writeQuestion(q: Question): string {
  const out = [`${q.n}. ${q.stem}`, ...q.options.map((o, i) => `${LETTERS[i]}) ${o}`)];
  if (q.answer >= 0) out.push(`Answer: ${LETTERS[q.answer]}`);
  if (q.keyChecked) out.push("Key checked: yes");
  if (q.objective) out.push(`Objective: ${q.objective}`);
  if (q.passage) out.push(`Passage: "${q.passage}"`);
  if (q.why) out.push(`Why: ${q.why}`);
  return out.join("\n");
}

export function objectiveOf(doc: Doc, q: Question): Objective | undefined {
  const said = q.objective.toLowerCase();
  if (!said) return undefined;
  return doc.objectives.find((o) => (o.code && said.includes(o.code.toLowerCase())) || said === normal(o.text)) ??
    doc.objectives.find((o) => String(o.n) === /^(?:lo|obj(?:ective)?)?\s*(\d+)\b/.exec(said)?.[1]);
}
