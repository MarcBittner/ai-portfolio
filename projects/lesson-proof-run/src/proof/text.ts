import type { Block, Lesson, Limits, Practice } from "./types.ts";

export class BadLesson extends Error {}

export const MAX_TEXT = 200_000;
const MAX_LINES = 2_000;

/** Reads one lesson, as JSON or as plain text with labels ("Say:", "Show:", "Question:" and so on). */
export function readLessonText(input: string): Lesson {
  if (input.length > MAX_TEXT) throw new BadLesson(`The text is larger than ${MAX_TEXT / 1000} KB. Paste one lesson.`);
  const text = input.trim();
  if (!text) throw new BadLesson("The text box is empty.");
  if (text.startsWith("{") || text.startsWith("[")) {
    let data: unknown;
    try { data = JSON.parse(text); } catch { throw new BadLesson("This is not valid JSON."); }
    return lessonFromJson(data);
  }
  return fromPlain(text);
}

type Obj = Record<string, unknown>;
const isObj = (x: unknown): x is Obj => typeof x === "object" && x !== null && !Array.isArray(x);

/** Checks the shape of a lesson that came from a file, a paste or a model. */
export function lessonFromJson(data: unknown): Lesson {
  if (!isObj(data)) throw new BadLesson("A lesson is one JSON object with blocks and practice.");
  const str = (o: Obj, k: string, where: string): string => {
    const v = o[k];
    if (v === undefined || v === null) return "";
    if (typeof v === "number") return String(v);
    if (typeof v !== "string") throw new BadLesson(`${where}.${k} must be text.`);
    return v;
  };
  const list = (o: Obj, k: string, where: string): unknown[] => {
    const v = o[k];
    if (v === undefined || v === null) return [];
    if (!Array.isArray(v)) throw new BadLesson(`${where}${k} must be a list.`);
    return v;
  };
  const texts = (o: Obj, k: string, where: string) => list(o, k, `${where}.`).map((v) => {
    if (typeof v !== "string" && typeof v !== "number") throw new BadLesson(`${where}.${k} must be a list of texts.`);
    return String(v);
  });
  const each = (k: string) => list(data, k, "").map((v, i) => { if (!isObj(v)) throw new BadLesson(`${k} ${i + 1} must be an object.`); return v; });

  // Ids are given here, not taken from the input, so two lines never share one.
  const blocks: Block[] = each("blocks").map((b, i) => ({ id: `b${i + 1}`, say: str(b, "say", `blocks ${i + 1}`), show: str(b, "show", `blocks ${i + 1}`) }));
  const practice: Practice[] = each("practice").map((p, i) => {
    const w = `practice ${i + 1}`;
    return { id: `p${i + 1}`, question: str(p, "question", w), choices: texts(p, "choices", w), answer: str(p, "answer", w), calculation: str(p, "calculation", w), hint: str(p, "hint", w), steps: texts(p, "steps", w) };
  });
  const lines = blocks.length * 2 + practice.reduce((n, p) => n + 4 + p.choices.length + p.steps.length, 0);
  if (!lines) throw new BadLesson("This lesson has no blocks and no practice.");
  if (lines > MAX_LINES) throw new BadLesson(`A lesson can have ${MAX_LINES} lines at most.`);
  const out: Lesson = { id: str(data, "id", "lesson") || "lesson", grade: Number(data.grade) || 0, skill: str(data, "skill", "lesson"), blocks, practice };
  if (typeof data.child === "number") out.child = data.child;
  if (typeof data.theme === "string") out.theme = data.theme;
  if (isObj(data.limits)) out.limits = data.limits as Partial<Limits>;
  return out;
}

const LABELS: Record<string, string> = {
  grade: "grade", skill: "skill", say: "say", voice: "say", show: "show", screen: "show", question: "question", q: "question", choice: "choice", option: "choice",
  choices: "choices", answer: "answer", calculation: "calculation", hint: "hint", step: "step",
};

function fromPlain(text: string): Lesson {
  const lesson: Lesson = { id: "lesson", grade: 0, skill: "", blocks: [], practice: [] };
  const rows = text.split(/\r?\n/).map((r) => r.trim()).filter(Boolean);
  if (rows.length > MAX_LINES) throw new BadLesson(`A lesson can have ${MAX_LINES} lines at most.`);
  let p: Practice | null = null;
  const practice = (): Practice => {
    if (!p) { p = { id: `p${lesson.practice.length + 1}`, question: "", choices: [], answer: "", calculation: "", hint: "", steps: [] }; lesson.practice.push(p); }
    return p;
  };
  const block = (b: Partial<Block>) => lesson.blocks.push({ id: `b${lesson.blocks.length + 1}`, say: "", show: "", ...b });
  for (const row of rows) {
    const m = /^([a-z]+)(?:\s+\d+)?\s*[:.]\s*(.*)$/i.exec(row);
    const label = m ? LABELS[m[1]!.toLowerCase()] : undefined;
    const value = label ? m![2]! : row;
    switch (label) {
      case "grade": lesson.grade = Number(/\d+/.exec(value)?.[0] ?? 0); break;
      case "skill": lesson.skill = value; break;
      case "say": block({ say: value }); break;
      case "show": {
        const last = lesson.blocks.at(-1);
        if (last && last.say && !last.show) last.show = value; else block({ show: value });
        break;
      }
      case "question": p = null; practice().question = value; break;
      case "choice": practice().choices.push(value); break;
      case "choices": practice().choices.push(...value.split("|").map((c) => c.trim()).filter(Boolean)); break;
      case "answer": practice().answer = value; break;
      case "calculation": practice().calculation = value; break;
      case "hint": practice().hint = value; break;
      case "step": practice().steps.push(value); break;
      default: block({ show: value });
    }
  }
  return lesson;
}
