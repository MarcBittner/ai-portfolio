import { check, type Finding, percent, type Report, type Settings, passageState, betterOption } from "./core/check";
import * as fix from "./core/fixes";
import { LETTERS } from "./core/parse";

export type Action =
  | { kind: "text"; label: string; apply: (text: string) => string; said: string; main?: boolean }
  | { kind: "settings"; label: string; change: Partial<Settings>; said: string; main?: boolean }
  | { kind: "passage"; label: string; question: number; main?: boolean }
  | { kind: "source"; label: string; quote: string }
  | { kind: "edit"; label: string; line: number; main?: boolean };

const ORDER = ["long", "empty", "noquiz", "nolesson", "objectives", "shortcut", "answers", "key", "passage", "answer", "options", "objective", "count", "level", "read", "fact", "rights", "alt", "video", "heading", "link"];
export const inOrder = (list: Finding[]) => [...list].sort((a, b) => ORDER.indexOf(a.rule) - ORDER.indexOf(b.rule));

/** What can be done about a finding, the safest first. */
export function actionsFor(f: Finding, r: Report): Action[] {
  const text = r.doc.text;
  const q = r.doc.questions.find((x) => x.n === f.question);
  const edit = (main = false): Action => ({ kind: "edit", label: "Edit the draft here", line: f.line, main });
  const out: Action[] = [];
  switch (f.rule) {
    case "shortcut": {
      const n = fix.cuttable(text).length;
      if (n) out.push({ kind: "text", label: `Cut the explanation out of ${n} key${n > 1 ? "s" : ""}`, main: true, apply: fix.trimKeys,
        said: `Cut the explanation out of ${n} key${n > 1 ? "s" : ""}. Students now see it as feedback after they answer. Done by a fixed rule.` });
      const letter = r.shortcuts.find((s) => s.id === "letter")!;
      if (letter.chance > 0.05) out.push({ kind: "text", label: "Spread the keys over the letters", main: !n, apply: fix.spreadKeys, said: "Moved the right answers so that each letter is used about equally often." });
      if (!n) {
        const holds = (change: Partial<Settings>) => !check(text, { ...r.settings, ...change }).stops.some((x) => x.rule === "shortcut");
        const cut = [70, 75, 80, 85, 90, 100].find((c) => c > r.settings.cut && holds({ cut: c }));
        const tries = [5, 3, 2, 1].find((t) => t < r.settings.tries && holds({ tries: t }));
        if (cut) out.push({ kind: "settings", label: `Raise the pass mark to ${cut}%`, change: { cut }, said: `The pass mark is now ${cut}%.`, main: !out.length });
        if (tries) out.push({ kind: "settings", label: `Allow ${tries} ${tries > 1 ? "tries" : "try"}`, change: { tries }, said: `Students now have ${tries} ${tries > 1 ? "tries" : "try"}.`, main: !out.length });
      }
      break;
    }
    case "answers":
      out.push({ kind: "settings", label: "Hide the right answers between tries", change: { showAnswers: false }, said: "Right answers stay hidden between tries.", main: true });
      out.push({ kind: "settings", label: "Allow one try", change: { tries: 1 }, said: "Students now have one try." });
      break;
    case "key": {
      const to = betterOption(q!);
      out.push({ kind: "text", label: `Change the key to ${LETTERS[to]}`, main: true, apply: (t) => fix.setKey(t, q!.n, to), said: `Question ${q!.n}: the key is now ${LETTERS[to]}.` });
      out.push({ kind: "text", label: "The key is right", apply: (t) => fix.confirmKey(t, q!.n), said: `Question ${q!.n}: you confirmed the key.` });
      break;
    }
    case "passage": {
      const state = passageState(r.doc, q!);
      const many = fix.linkable(text);
      if (many.includes(q!.n)) {
        out.push({ kind: "text", label: "Use the closest passage", main: true, apply: (t) => fix.linkPassages(t, q!.n), said: `Question ${q!.n} now names the closest sentence of the lesson. Read it before you trust it.` });
        if (many.length > 1) out.push({ kind: "text", label: `Do this for ${many.length} questions`, apply: (t) => fix.linkPassages(t), said: `Linked ${many.length} questions to the closest sentence of the lesson. Read them before you trust them.` });
      }
      if (state === "off") out.push({ kind: "text", label: "The passage does teach it", apply: (t) => fix.confirmKey(t, q!.n), said: `Question ${q!.n}: you confirmed the passage.` });
      out.push({ kind: "passage", label: "Draft the missing passage", question: q!.n, main: !many.includes(q!.n) });
      out.push({ kind: "text", label: "Remove the question", apply: (t) => fix.removeQuestion(t, q!.n), said: `Removed question ${q!.n}.` });
      break;
    }
    case "objective": {
      const n = fix.suggestObjective(r.doc, q!);
      if (n) out.push({ kind: "text", label: `Tie it to objective ${n}`, main: true, apply: (t) => fix.setObjective(t, q!.n, n), said: `Question ${q!.n} now belongs to objective ${n}.` });
      break;
    }
    case "count":
      if (r.settings.perObjective > 1) {
        const own = Number(/has (\d+)/.exec(f.title)?.[1] ?? 0);
        if (own) out.push({ kind: "settings", label: `Accept ${own} per objective`, change: { perObjective: own }, said: `The minimum is now ${own} per objective.` });
      }
      break;
    case "read":
      out.push({ kind: "text", label: "The passage is right, keep it", main: true, apply: (t) => fix.markRead(t, f.quote!), said: "The new passage is part of the lesson." });
      break;
    case "fact":
      out.push({ kind: "text", label: "Remove the sentence", main: true, apply: (t) => fix.removeSentence(t, f.quote!), said: "Removed the sentence that has no source." });
      out.push({ kind: "source", label: "Add its source", quote: f.quote! });
      break;
    case "alt":
    case "rights":
      out.push({ kind: "text", label: "Take the picture out", main: f.rule === "rights", apply: (t) => fix.removePicture(t, f.file!), said: `Took out ${f.file} and its credit line.` });
      break;
  }
  if (f.level === "stop" || f.rule !== "reading") out.push(edit(!out.length));
  return out;
}

const same = (f: Finding) => `${f.rule}|${f.question ?? f.objective ?? f.file ?? f.quote ?? ""}`;

/** What a fix does to the whole draft, worked out by checking the result before anyone presses the button. */
export function effect(before: Report, a: Action): string | null {
  if (a.kind !== "text" && a.kind !== "settings") return null;
  const after = a.kind === "text" ? check(a.apply(before.doc.text), before.settings) : check(before.doc.text, { ...before.settings, ...a.change });
  const had = new Set(before.stops.map(same));
  const has = new Set(after.stops.map(same));
  const fresh = after.stops.filter((f) => !had.has(same(f)));
  const cleared = before.stops.filter((f) => !has.has(same(f))).length;
  const parts = [`Fixes ${cleared} of ${before.stops.length}`];
  if (fresh.length) parts.push(`but adds: ${fresh[0].title}${fresh.length > 1 ? ` and ${fresh.length - 1} more` : ""}`);
  const learned = after.learner.chance;
  if (Math.abs(learned - before.learner.chance) > 0.005) parts.push(`a student who learned it passes ${percent(learned)} of the time`);
  return `${parts.join(", ")}.`;
}
