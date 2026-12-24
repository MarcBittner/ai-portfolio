import { checkAnswer, checkCalculation, checkChoices, checkLine, checkQuestion, checkSay, checkStep, checkTheme } from "./lines.ts";
import type { LineCheck, Verdict } from "./types.ts";

export type Row = { id: string; set: "dev" | "holdout" | "stories"; kind: string; grade: number; line: string; context: string; label: "right" | "wrong"; mistake: string };
export type Score = {
  lines: number; wrong: number; right: number;
  wrongPassed: number; rightStopped: number; notChecked: number; notCheckedWrong: number;
  seconds: number;
};
export type Judged = Row & { got: LineCheck };

/** A small CSV reader: quoted fields, doubled quotes, line breaks inside quotes. */
export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i]!;
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell.replace(/\r$/, "")); rows.push(row); row = []; cell = ""; }
    else cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  return rows.filter((r) => r.length > 1);
}

export function readRows(csv: string): Row[] {
  const [, ...rows] = parseCsv(csv.replace(/^\uFEFF/, ""));
  return rows.map(([id, set, kind, grade, line, context, label, mistake]) => ({
    id: id!, set: set as Row["set"], kind: kind!, grade: Number(grade), line: line!, context: context ?? "", label: label as Row["label"], mistake: mistake ?? "",
  }));
}

const RANK: Verdict[] = ["wrong", "not_checked", "right", "words"];
const worst = (a: LineCheck[]): LineCheck => a.reduce((x, y) => (RANK.indexOf(y.verdict) < RANK.indexOf(x.verdict) ? y : x));

export function judge(r: Row): LineCheck {
  switch (r.kind) {
    case "say": return checkSay(r.line, r.context, r.grade);
    case "choices": return worst(checkChoices(r.line.split("|").map((c) => c.trim()), r.context, r.grade));
    case "answer": return checkAnswer(r.line, r.context, r.grade);
    case "question": return worst([checkQuestion(r.line, r.context, r.grade), checkCalculation(r.context, r.grade)]);
    case "step":
    case "hint": return checkStep(r.line, { question: r.context, calculation: "", answer: "" }, r.grade);
    case "theme": {
      const t = checkTheme(r.context, r.line);
      return t ? { verdict: "wrong", kind: "theme", reason: t } : { verdict: "right" };
    }
    default: return checkLine(r.line, r.grade);
  }
}

export function score(rows: Row[]): { score: Score; judged: Judged[] } {
  const t = performance.now();
  const judged = rows.map((r) => ({ ...r, got: judge(r) }));
  const seconds = (performance.now() - t) / 1000;
  const n = (f: (j: Judged) => boolean) => judged.filter(f).length;
  // "words" does not stop a lesson, so a wrong line with that verdict counts as passed.
  const passes = (j: Judged) => j.got.verdict === "right" || j.got.verdict === "words";
  return {
    judged,
    score: {
      lines: rows.length, wrong: n((j) => j.label === "wrong"), right: n((j) => j.label === "right"),
      wrongPassed: n((j) => j.label === "wrong" && passes(j)),
      rightStopped: n((j) => j.label === "right" && j.got.verdict === "wrong"),
      notChecked: n((j) => j.got.verdict === "not_checked"),
      notCheckedWrong: n((j) => j.got.verdict === "not_checked" && j.label === "wrong"),
      seconds,
    },
  };
}
