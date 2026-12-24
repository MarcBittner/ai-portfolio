import type { VerdictView } from "../view";
import { compareDocs } from "./compare";
import { find, numbers } from "./numbering";
import { render } from "./refs";
import type { Doc, Op, Verdict } from "./types";

export function verdictView(v: Verdict, ops: Op[], current: Doc): VerdictView {
  const now = numbers(current);
  const then = numbers(v.after);
  const editable = ops.flatMap((o) => {
    const id = o.kind === "insert" ? o.newId : o.kind === "delete" ? "" : o.clauseId;
    const c = find(v.after, id);
    return c ? [{ id, number: then.get(id)!, text: render(c.text, o.kind === "insert" ? then : now, new Map([...v.lost, ...now])) }] : [];
  });
  return {
    status: v.status, findings: v.findings, moved: v.moved, followed: v.followed, editable,
    preview: compareDocs(current, v.after, v.lost).filter((p) => p.state !== "same"),
  };
}
