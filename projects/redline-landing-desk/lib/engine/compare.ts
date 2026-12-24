import { diff, tokens } from "./diff";
import { numbers } from "./numbering";
import { render } from "./refs";
import type { Clause, Doc, Para, Seg } from "./types";

function segments(before: string, after: string): Seg[] {
  const a = tokens(before);
  const b = tokens(after);
  const out: Seg[] = [];
  const add = (t: Seg["t"], s: string) => void (s && out.push({ t, s }));
  let i = 0;
  for (const h of diff(a, b)) {
    add("same", a.slice(i, h.a0).join(""));
    add("del", a.slice(h.a0, h.a1).join(""));
    add("ins", b.slice(h.b0, h.b1).join(""));
    i = h.a1;
  }
  add("same", a.slice(i).join(""));
  return out;
}

/** Every clause of `after`, with what changed since `before` marked, and deleted clauses kept in their old place. */
export function compareDocs(before: Doc, after: Doc, lost?: Map<string, string>): Para[] {
  const old = new Map([...(lost ?? []), ...numbers(before)]);
  const now = numbers(after);
  const was = new Map(before.map((c) => [c.id, c]));
  const here = new Set(after.map((c) => c.id));
  const order: Clause[] = [...after];
  before.forEach((c, i) => {
    if (here.has(c.id)) return;
    const prev = before[i - 1];
    order.splice(prev ? order.findIndex((x) => x.id === prev.id) + 1 : 0, 0, c);
  });
  return order.map((c, i) => {
    const b = was.get(c.id);
    const gone = !here.has(c.id);
    const oldText = b ? render(b.text, old) : "";
    const newText = gone ? "" : render(c.text, now, old);
    const number = gone ? "" : now.get(c.id)!;
    const oldNumber = b ? old.get(c.id)! : "";
    const state = gone ? "deleted" : !b ? "added" : oldText !== newText || number !== oldNumber || b.heading !== c.heading ? "changed" : "same";
    return { id: c.id, prevId: order[i - 1]?.id ?? null, depth: c.depth, number, oldNumber, heading: c.heading, state, segs: segments(oldText, newText) };
  });
}
