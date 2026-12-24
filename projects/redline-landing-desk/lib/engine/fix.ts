import { evaluate, type Case } from "./evaluate";
import { find } from "./numbering";
import { rebind, splice } from "./prepare";
import { clean } from "./refs";
import type { Doc, Fix, Op } from "./types";

export class FixError extends Error {}

const whole = (phrase: string) => new RegExp(`(?<![\\p{L}\\p{N}])${phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\p{L}\\p{N}])`, "gu");

interface Input {
  ops: Op[];
  fix: Fix;
  /** repoint: id of the clause to cite. term: the wording to use instead. */
  target?: string;
  at: Case["at"];
  current: Doc;
  version: number;
}

/** Returns new ops. Untouched ops keep the version they were drafted on, so their own checks still run. */
export function applyFix({ ops, fix, target, at, current, version }: Input): Op[] {
  const swap = (i: number, op: Op) => ops.map((o, k) => (k === i ? op : o));
  switch (fix.kind) {
    case "requote": {
      const op = ops[fix.op];
      if (op?.kind !== "misquote") throw new FixError("This redline no longer needs that.");
      return swap(fix.op, splice(at(op.base), op.base, op.clauseId, fix.wording, op.replace));
    }
    case "figure": {
      const op = ops[fix.op];
      if (!op || !("text" in op) || !op.text.includes(fix.added)) throw new FixError("That figure is no longer in the redline.");
      return swap(fix.op, { ...op, text: op.text.replace(fix.added, () => fix.removed) });
    }
    case "term": {
      if (!target?.trim()) throw new FixError("Choose the defined term to use.");
      return ops.map((o) => ("text" in o && (o.kind === "insert" ? o.newId : o.clauseId) === fix.clauseId ? { ...o, text: o.text.replace(whole(fix.phrase), () => clean(target)) } : o));
    }
    case "take": {
      const op = ops[fix.op];
      if (!op || op.kind === "insert" || op.kind === "misquote") throw new FixError("There is no conflict to settle.");
      if (op.kind === "delete") return swap(fix.op, { ...op, base: version });
      const merged = find(evaluate({ ops: [op], instruction: "", at, current }).after, op.clauseId);
      if (!merged) throw new FixError("The clause is gone.");
      return swap(fix.op, { ...op, base: version, text: merged.text });
    }
    case "repoint": {
      if (!target || target === fix.fromId || !find(current, target)) throw new FixError("Choose a clause that is in the contract.");
      const [from, to] = [`⟦${fix.fromId}⟧`, `⟦${target}⟧`];
      const i = ops.findIndex((o) => "text" in o && (o.kind === "insert" ? o.newId : o.clauseId) === fix.clauseId);
      const op = ops[i];
      if (op && "text" in op && op.text.includes(from)) return swap(i, { ...op, text: op.text.replaceAll(from, to) });
      const merged = find(evaluate({ ops, instruction: "", at, current }).after, fix.clauseId);
      if (!merged) throw new FixError("The clause is gone.");
      const next: Op = { kind: "rewrite", base: version, clauseId: fix.clauseId, text: merged.text.replaceAll(from, to) };
      return op ? swap(i, next) : [...ops, next];
    }
  }
}

/** A person's own wording for one clause of the redline, read against the contract as it is now. */
export function reword(ops: Op[], clauseId: string, plain: string, c: Pick<Input, "at" | "current" | "version">): Op[] {
  const i = ops.findIndex((o) => (o.kind === "insert" ? o.newId : o.clauseId) === clauseId);
  const op = ops[i];
  if (!op || op.kind === "delete") throw new FixError("This redline does not change that clause.");
  if (op.kind === "insert") return ops.map((o, k) => (k === i ? { ...op, text: rebind(op.text, clean(plain).trim(), at(op, c)) } : o));
  const now = find(c.current, clauseId);
  if (!now) throw new FixError("The clause has been deleted.");
  return ops.map((o, k) => (k === i ? { kind: "rewrite", base: c.version, clauseId, text: rebind(now.text, clean(plain).trim(), c.current) } : o));
}
const at = (op: Op, c: Pick<Input, "at">) => c.at(op.base);
