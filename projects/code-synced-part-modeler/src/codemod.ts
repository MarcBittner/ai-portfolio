import { PARAMS, POSITIVE, parse, run, type Statement } from "./lang";

export interface Change { from: number; to: number; insert: string }
export type Edit =
  | { op: "set"; target: string; param: string; value: number }
  | { op: "variable"; target: string; value: number }
  | { op: "addHole"; target: string };
export type EditResult = { ok: true; change: Change; source: string; summary: string } | { ok: false; reason: string };

const format = (n: number) => String(Math.round(n * 100) / 100);

// Every edit is one splice found through the syntax tree, so comments, spacing and variable names survive.
export function applyEdit(source: string, edit: Edit): EditResult {
  const parsed = parse(source);
  if (!parsed.ok) return { ok: false, reason: `Fix the code first: ${parsed.error.message}` };
  const statements = parsed.program.statements;
  const target: Statement | undefined = statements.find((s) => s.name === edit.target);
  if (!target) return { ok: false, reason: `There is nothing called "${edit.target}"` };
  let change: Change;
  let summary: string;
  if (edit.op === "variable") {
    if (target.kind !== "let") return { ok: false, reason: `"${edit.target}" is a shape, not a variable` };
    if (!Number.isFinite(edit.value)) return { ok: false, reason: "The value must be a number" };
    change = { from: target.value.span.from, to: target.value.span.to, insert: format(edit.value) };
    summary = `Set ${target.name} to ${format(edit.value)}`;
  } else {
    if (target.kind !== "feature") return { ok: false, reason: `"${edit.target}" is a variable, not a shape` };
    if (edit.op === "set") {
      if (!PARAMS[target.shape].includes(edit.param)) return { ok: false, reason: `A ${target.shape} has no "${edit.param}"` };
      if (!Number.isFinite(edit.value)) return { ok: false, reason: "The value must be a number" };
      if (POSITIVE.has(edit.param) && edit.value <= 0) return { ok: false, reason: `${edit.param} must be greater than zero` };
      const arg = target.args.find((a) => a.name === edit.param);
      if (arg) change = { from: arg.value.span.from, to: arg.value.span.to, insert: format(edit.value) };
      else {
        const last = target.args.at(-1);
        const at = last ? last.value.span.to : target.span.to - 1;
        change = { from: at, to: at, insert: `${last ? ", " : ""}${edit.param}: ${format(edit.value)}` };
      }
      summary = `Set ${target.name}.${edit.param} to ${format(edit.value)}`;
    } else {
      if (target.shape !== "box") return { ok: false, reason: "Holes can only be added to a box" };
      const scene = run(source);
      if (!scene.ok) return { ok: false, reason: `Fix the code first: ${scene.error.message}` };
      const box = scene.solids.find((s) => s.id === target.name)!;
      let n = 1;
      while (statements.some((s) => s.name === `hole${n}`)) n++;
      const x = box.x + (n % 2 ? 1 : -1) * box.width / 3;
      const y = box.y + (n % 4 < 2 ? 1 : -1) * box.depth / 4;
      const line = `hole${n} = hole(x: ${format(x)}, y: ${format(y)}, z: ${format(box.z)}, radius: 3, height: ${format(box.height + 0.2)})`;
      change = { from: source.length, to: source.length, insert: `${source.endsWith("\n") ? "" : "\n"}${line}\n` };
      summary = `Add hole${n} to ${target.name}`;
    }
  }
  const next = source.slice(0, change.from) + change.insert + source.slice(change.to);
  const check = run(next);
  if (!check.ok) return { ok: false, reason: `That edit would break the model: ${check.error.message}` };
  return { ok: true, change, source: next, summary };
}
