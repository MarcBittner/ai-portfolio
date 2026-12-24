import { diff, tokens } from "./diff";
import { find as clauseById, idsByNumber, numbers } from "./numbering";
import { bind, clean, render } from "./refs";
import type { Doc, DraftOp, Op } from "./types";

export class DraftError extends Error {}

/** Folds curly quotes and runs of white space, keeping a map back to the original offsets. */
function fold(s: string): { text: string; at: number[] } {
  let text = "";
  const at: number[] = [];
  for (let i = 0; i < s.length; i++) {
    let ch = s[i];
    if (/\s/.test(ch)) {
      if (text.endsWith(" ")) continue;
      ch = " ";
    } else if ("“”".includes(ch)) ch = '"';
    else if ("‘’".includes(ch)) ch = "'";
    text += ch;
    at.push(i);
  }
  at.push(s.length);
  return { text, at };
}

export function locate(hay: string, needle: string): { hits: number; from: number; to: number } {
  const h = fold(hay);
  const n = fold(needle.trim()).text;
  const lead = /^\s/.test(needle) && h.text.includes(` ${n}`) ? " " : "";
  const q = lead + n;
  if (!n) return { hits: 0, from: 0, to: 0 };
  let hits = 0;
  let first = -1;
  for (let i = h.text.indexOf(q); i >= 0; i = h.text.indexOf(q, i + 1)) {
    if (!hits++) first = i;
  }
  return hits ? { hits, from: h.at[first], to: h.at[first + q.length - 1] + 1 } : { hits, from: 0, to: 0 };
}

/**
 * Binds plain wording against a bound original. Unchanged words keep the binding they had;
 * only the new words are looked up in this version's numbering.
 */
export function rebind(original: string, plain: string, doc: Doc): string {
  const from = tokens(original);
  const shown = tokens(render(original, numbers(doc)));
  const next = tokens(plain);
  const bound = tokens(bind(plain, idsByNumber(doc)));
  if (from.length !== shown.length || next.length !== bound.length) return bound.join("");
  let out = "";
  let i = 0;
  for (const h of diff(shown, next)) {
    out += from.slice(i, h.a0).join("") + bound.slice(h.b0, h.b1).join("");
    i = h.a1;
  }
  return out + from.slice(i).join("");
}

export function splice(doc: Doc, base: number, clauseId: string, find: string, replace: string): Op {
  const c = clauseById(doc, clauseId)!;
  const text = render(c.text, numbers(doc));
  const hit = locate(text, find);
  if (hit.hits !== 1) return { kind: "misquote", base, clauseId, find, replace, hits: hit.hits };
  const plain = text.slice(0, hit.from) + replace + text.slice(hit.to);
  return { kind: "rewrite", base, clauseId, text: rebind(c.text, plain, doc) };
}

/** Ties a draft to clause ids. Throws DraftError when it names a clause this version does not have. */
export function prepare(doc: Doc, version: number, draft: DraftOp[]): Op[] {
  const ids = idsByNumber(doc);
  const id = (n: string) => {
    const got = ids.get(n.trim().replace(/^clause\s+/i, "").replace(/\.$/, ""));
    if (!got) throw new DraftError(`There is no clause ${n} in version ${version}.`);
    return got;
  };
  const ops: Op[] = [];
  for (const d of draft) {
    if (d.kind === "delete") ops.push({ kind: "delete", base: version, clauseId: id(d.clause) });
    else if (d.kind === "insert")
      ops.push({
        kind: "insert", base: version, afterId: id(d.after), newId: crypto.randomUUID().slice(0, 8),
        heading: clean(d.heading).trim(), text: bind(clean(d.text).trim(), ids),
      });
    else {
      const clauseId = id(d.clause);
      const same = ops.findIndex((o) => o.kind === "rewrite" && o.clauseId === clauseId);
      if (same < 0) ops.push(splice(doc, version, clauseId, clean(d.find), clean(d.replace)));
      else {
        // A second edit to a clause this draft already changed works on the changed wording.
        const prev = ops[same] as Extract<Op, { kind: "rewrite" }>;
        const temp = doc.map((c) => (c.id === clauseId ? { ...c, text: prev.text } : c));
        const next = splice(temp, version, clauseId, clean(d.find), clean(d.replace));
        if (next.kind === "rewrite") ops[same] = next;
        else ops.push(next);
      }
    }
  }
  return ops;
}
