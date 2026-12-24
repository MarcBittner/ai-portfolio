import { diff, merge3, tokens } from "./diff";
import { figures, mismatches } from "./figures";
import { find, numbers, subtreeEnd } from "./numbering";
import { locate } from "./prepare";
import { label, looseRefs, refIds, refPhrases, render } from "./refs";
import { definitions, mentions, nearestTerm, undefinedPhrases, usesOf } from "./terms";
import type { Clause, Doc, Finding, MovedRef, Op, Status, Verdict } from "./types";

export interface Case {
  ops: Op[];
  /** What the drafter was asked for. Empty when a person wrote the wording: then no figure is "unasked". */
  instruction: string;
  at: (version: number) => Doc;
  current: Doc;
}

function hash(s: string): string {
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0;
  return h.toString(36);
}
const finding = (f: Omit<Finding, "key">): Finding => ({ ...f, key: `${f.kind}-${hash(`${f.clauseId ?? ""}|${f.title}|${f.detail}`)}` });
const quote = (s: string) => `“${s}”`;
const weight = (level: Finding["level"]) => ({ block: 3, conflict: 2, confirm: 1 })[level];

/** The words an op takes out and puts in, compared with the version it was written against. */
function edits(before: string, after: string): { out: string; in: string } {
  const a = tokens(before);
  const b = tokens(after);
  const hs = diff(a, b);
  return { out: hs.map((h) => a.slice(h.a0, h.a1).join("")).join(" "), in: hs.map((h) => b.slice(h.b0, h.b1).join("")).join(" ") };
}

/** Words that decide whether something is a duty, a choice or forbidden. */
const DUTY = /^(?:shall|must|may|will|should|not|never|only|unless|except)$/i;
function duties(e: { out: string; in: string }, instruction: string): { out: string[]; in: string[] } {
  const list = (s: string) => tokens(s).filter((t) => DUTY.test(t)).map((t) => t.toLowerCase());
  const minus = (a: string[], b: string[]) => {
    const rest = [...b];
    return a.filter((w) => (rest.includes(w) ? (rest.splice(rest.indexOf(w), 1), false) : true));
  };
  const asked = list(instruction);
  const [o, i] = [list(e.out), list(e.in)];
  return { out: [...new Set(minus(o, i))].filter((w) => !asked.includes(w)), in: [...new Set(minus(i, o))].filter((w) => !asked.includes(w)) };
}

/** The stretch of a clause closest to words that are not in it. */
export function nearestWording(text: string, wanted: string): string {
  const all = tokens(text);
  const isWord = (t: string) => /[\p{L}\p{N}]/u.test(t);
  const want = tokens(wanted).filter(isWord).map((t) => t.toLowerCase());
  const at = all.flatMap((t, i) => (isWord(t) ? [i] : []));
  let best = "";
  let score = 0.5;
  for (let size = Math.max(1, want.length - 1); size <= want.length + 1; size++)
    for (let i = 0; i + size <= at.length; i++) {
      const words = at.slice(i, i + size).map((k) => all[k].toLowerCase());
      const changed = diff(words, want).reduce((n, h) => n + h.a1 - h.a0 + h.b1 - h.b0, 0);
      const s = 1 - changed / (words.length + want.length);
      if (s > score) {
        score = s;
        best = all.slice(at[i], at[i + size - 1] + 1).join("");
      }
    }
  return best;
}

export function evaluate({ ops, instruction, at, current }: Case): Verdict {
  const now = numbers(current);
  const found: Finding[] = [];
  let after: Doc = [...current];
  const touched = new Set<string>();
  /** clause id -> wording this redline brings in, for checks that only concern the redline's own words */
  const brought: { op: number; id: string; before: string; text: string }[] = [];

  const gone = (id: string, base: Doc) =>
    found.push(finding({
      level: "block", kind: "gone", clauseId: id, title: `Clause ${numbers(base).get(id)} has been deleted since this was drafted`,
      detail: `It read ${quote(label(base, id))}. There is nothing left for this redline to change.`,
    }));

  ops.forEach((op, i) => {
    const base = at(op.base);
    if (op.kind === "insert") {
      const inBase = base.findIndex((c) => c.id === op.afterId);
      const anchor = base[inBase];
      let place = after.findIndex((c) => c.id === op.afterId);
      if (place < 0) {
        // Its neighbour is gone: fall back to the clause before that one, and say so.
        const earlier = base.slice(0, inBase).reverse().find((c) => c.depth === anchor.depth && after.some((x) => x.id === c.id));
        place = earlier ? after.findIndex((c) => c.id === earlier.id) : -1;
        if (place < 0) return void gone(op.afterId, base);
        found.push(finding({
          level: "confirm", kind: "place", title: "The clause it was meant to follow has been deleted",
          detail: `It would now come after clause ${now.get(earlier!.id)}, ${quote(label(current, earlier!.id))}.`,
        }));
      }
      const fresh: Clause = { id: op.newId, depth: anchor.depth, heading: op.heading, text: op.text };
      const end = subtreeEnd(after, place);
      after = [...after.slice(0, end), fresh, ...after.slice(end)];
      touched.add(op.newId);
      brought.push({ op: i, id: op.newId, before: "", text: op.text });
      return;
    }

    const was = find(base, op.clauseId);
    const is = find(after, op.clauseId);
    if (!was) return void gone(op.clauseId, current);
    if (op.kind === "misquote") {
      const shown = render(was.text, numbers(base));
      const n = numbers(base).get(op.clauseId);
      if (op.hits > 1)
        found.push(finding({
          level: "block", kind: "quote", clauseId: op.clauseId, title: `The words to replace occur ${op.hits} times in clause ${n}`,
          detail: `${quote(op.find)} does not say which one is meant. Revise the wording by hand.`,
        }));
      else {
        const elsewhere = base.filter((c) => locate(render(c.text, numbers(base)), op.find).hits).map((c) => numbers(base).get(c.id));
        const near = nearestWording(shown, op.find);
        found.push(finding({
          level: "block", kind: "quote", clauseId: op.clauseId, title: `Quotes words that are not in clause ${n}`,
          detail: `The redline replaces ${quote(op.find)}. ` +
            (near ? `The clause says ${quote(near)}.` : elsewhere.length ? `Those words are in clause ${elsewhere.join(", ")}.` : "Nothing in the clause comes close."),
          fix: near && locate(shown, near).hits === 1 ? { kind: "requote", op: i, wording: near } : undefined,
        }));
      }
      return;
    }
    if (!is && find(current, op.clauseId)) {
      // Another edit of this same redline took it out.
      if (op.kind === "rewrite")
        found.push(finding({
          level: "block", kind: "gone", clauseId: op.clauseId, title: `This redline deletes clause ${now.get(op.clauseId)} and also changes it`,
          detail: "Dismiss it and ask for one or the other.",
        }));
      return;
    }
    if (!is) return void gone(op.clauseId, base);
    if (op.kind === "delete") {
      const b0 = base.indexOf(was);
      const a0 = after.indexOf(is);
      const a1 = subtreeEnd(after, a0);
      // Compared with the contract, not with `after`: this redline's own earlier edits are no conflict.
      const c0 = current.findIndex((c) => c.id === op.clauseId);
      const c1 = subtreeEnd(current, c0);
      const key = (d: Doc, from: number, to: number) => d.slice(from, to).map((c) => `${c.id}${c.heading}${c.text}`).join("\n");
      if (key(base, b0, subtreeEnd(base, b0)) !== key(current, c0, c1)) {
        const words = (d: Doc, from: number, to: number) => d.slice(from, to).map((c) => render(`${c.heading} ${c.text}`, numbers(d), now).trim()).join("\n");
        found.push(finding({
          level: "conflict", kind: "conflict", clauseId: op.clauseId, title: `Clause ${now.get(op.clauseId)} was edited after this deletion was drafted`,
          detail: "Someone worked on wording this redline removes.",
          versions: [{ drafted: words(base, b0, subtreeEnd(base, b0)), now: words(current, c0, c1), redline: "" }],
          fix: { kind: "take", op: i },
        }));
      }
      after.slice(a0, a1).forEach((c) => touched.add(c.id));
      after = [...after.slice(0, a0), ...after.slice(a1)];
      return;
    }

    const m = merge3(was.text, is.text, op.text);
    touched.add(op.clauseId);
    brought.push({ op: i, id: op.clauseId, before: was.text, text: op.text });
    after = after.map((c) => (c.id === op.clauseId ? { ...c, text: m.text } : c));
    const n = now.get(op.clauseId);
    if (m.conflicts.length)
      found.push(finding({
        level: "conflict", kind: "conflict", clauseId: op.clauseId, title: `Clause ${n}: the same words were changed after this was drafted`,
        detail: m.conflicts.map((c) => `${c.now} / ${c.redline}`).join("; "),
        versions: m.conflicts.map((c) => ({
          drafted: render(c.drafted, numbers(base), now), now: render(c.now, now), redline: render(c.redline, now, numbers(base)),
        })),
        fix: { kind: "take", op: i },
      }));
    else
      for (const s of m.shared)
        found.push(finding({
          level: "confirm", kind: "sentence", clauseId: op.clauseId, title: `Clause ${n}: the same sentence was changed after this was drafted`,
          detail: `The edits do not overlap, but nobody has read the result yet: ${quote(render(s, now, numbers(base)))}`,
        }));
  });

  const then = numbers(after);
  const name = (id: string) => now.get(id) || then.get(id) || "";
  const oldNumber = (id: string) => now.get(id) ?? ops.map((o) => numbers(at(o.base)).get(id)).find(Boolean) ?? "?";
  const asRead = new Map([...then, ...now]);
  const own = new Map(brought.map((b) => [b.id, b]));

  // References. Problems the contract already had are not this redline's doing.
  const alive = new Set(after.map((c) => c.id));
  for (const c of after) {
    const before = find(current, c.id)?.text ?? "";
    for (const id of new Set(refIds(c.text)))
      if (!alive.has(id)) {
        const cites = own.get(c.id) && refIds(own.get(c.id)!.text).includes(id) && !refIds(before).includes(id);
        found.push(finding({
          level: "block", kind: "reference", clauseId: c.id,
          title: cites ? `Cites clause ${oldNumber(id)}, which has been deleted` : `Clause ${name(c.id)} would point to a deleted clause`,
          detail: `It says ${quote(render(phraseWith(c.text, id), new Map([...asRead, [id, oldNumber(id)]])).replaceAll(" [deleted]", ""))}. Point it to another clause, or change the wording.`,
          fix: { kind: "repoint", clauseId: c.id, fromId: id },
        }));
      }
    const had = looseRefs(before);
    for (const n of new Set(looseRefs(c.text)))
      if (!had.includes(n))
        found.push(finding({
          level: "block", kind: "reference", clauseId: c.id, title: `Cites clause ${n}, which does not exist`,
          detail: "No clause had that number in the version this was drafted on.",
        }));
    const wrong = mismatches(before);
    for (const raw of mismatches(c.text))
      if (!wrong.includes(raw))
        found.push(finding({
          level: "block", kind: "mismatch", clauseId: c.id, title: `Clause ${name(c.id)}: words and figures disagree`,
          detail: `${quote(raw)} gives two different numbers.`,
        }));
  }

  // Defined terms.
  const defsNow = definitions(current);
  const defs = definitions(after);
  const terms = [...defs.keys()];
  const undefinedNow = [...defsNow.keys()].filter((t) => !defs.has(t));
  for (const [t, where] of usesOf(after, undefinedNow, terms))
    found.push(finding({
      level: "block", kind: "definition", title: `${quote(t)} loses its definition but is still used in clause ${where.map(name).join(", ")}`,
      detail: "Keep the definition, or change every clause that relies on it.",
    }));
  for (const [t, where] of defs)
    if (where.length > 1 && where.length > (defsNow.get(t)?.length ?? 0))
      found.push(finding({
        level: "confirm", kind: "definition", title: `${quote(t)} would be defined ${where.length} times`, detail: `In clause ${where.map(name).join(" and ")}.`,
      }));

  const wholeContract = current.map((c) => `${c.heading}\n${c.text}`).join("\n");
  for (const b of brought) {
    const e = edits(b.before, b.text);
    const seen = new Set<string>();
    const left = find(after, b.id);
    if (left && !left.heading && !left.text.trim())
      found.push(finding({
        level: "block", kind: "empty", clauseId: b.id, title: `Clause ${name(b.id)} would be left empty`,
        detail: "The number would stay with nothing beside it. Write the wording, or ask for the clause to be deleted.",
      }));
    const since = [...definitions(at(ops[b.op].base)).keys()].filter((t) => !defs.has(t) && !defsNow.has(t));
    for (const phrase of mentions(e.in, since, terms)) {
      seen.add(phrase);
      found.push(finding({
        level: "block", kind: "definition", clauseId: b.id, title: `Uses ${quote(phrase)}, whose definition has been removed since this was drafted`,
        detail: "Use a term the contract defines now, or change the wording.",
        fix: { kind: "term", clauseId: b.id, phrase, suggestion: nearestTerm(phrase, terms) },
      }));
    }
    for (const { phrase } of undefinedPhrases(b.text, terms)) {
      const partOfEdit = phrase.split(" ").some((w) => e.in.includes(w));
      if (seen.has(phrase) || !partOfEdit || wholeContract.includes(phrase)) continue;
      seen.add(phrase);
      found.push(finding({
        level: "confirm", kind: "term", clauseId: b.id, title: `${quote(phrase)} is not a defined term`,
        detail: "It is written like one. Use a term the contract defines, or confirm that it is a name.",
        fix: { kind: "term", clauseId: b.id, phrase, suggestion: nearestTerm(phrase, terms) },
      }));
    }
    if (instruction) {
      const asked = new Set(figures(instruction).map((f) => f.value));
      const outs = figures(e.out);
      const ins = figures(e.in);
      const added = ins.filter((f) => !outs.some((o) => o.value === f.value) && !asked.has(f.value));
      const removed = outs.filter((f) => !ins.some((o) => o.value === f.value) && !asked.has(f.value));
      const wanted = ins.filter((f) => asked.has(f.value) && !outs.some((o) => o.value === f.value));
      const list = (fs: { raw: string }[]) => fs.map((f) => f.raw).join(", ");
      if (added.length || removed.length > wanted.length)
        found.push(finding({
          level: "confirm", kind: "figure", clauseId: b.id,
          title: added.length && removed.length ? `Changes ${list(removed)} to ${list(added)}, which the instruction does not ask for`
            : wanted.length && !added.length ? `Takes out ${list(removed)}, but the instruction asks only for ${list(wanted)}`
            : added.length ? `Brings in ${list(added)}, which the instruction does not mention` : `Drops ${list(removed)}, which the instruction does not mention`,
          detail: `The instruction was ${quote(instruction)}.`,
          fix: added.length === 1 && removed.length === 1 ? { kind: "figure", op: b.op, added: added[0].raw, removed: removed[0].raw } : undefined,
        }));
      const d = b.before ? duties(e, instruction) : { out: [], in: [] };
      const say = (ws: string[]) => ws.map(quote).join(", ");
      if (d.out.length || d.in.length)
        found.push(finding({
          level: "confirm", kind: "duty", clauseId: b.id,
          title: `${d.out.length && d.in.length ? `Changes ${say(d.out)} to ${say(d.in)}` : d.in.length ? `Brings in ${say(d.in)}` : `Drops ${say(d.out)}`}, which the instruction does not mention`,
          detail: `Such a word can turn a duty into a choice. The instruction was ${quote(instruction)}.`,
        }));
    }
  }

  // References the redline itself cites, whose number moved between drafting and landing.
  const moved: MovedRef[] = [];
  for (const b of brought) {
    const drafted = numbers(at(ops[b.op].base));
    for (const id of new Set(refIds(edits(b.before, b.text).in))) {
      const [d, t] = [drafted.get(id), then.get(id)];
      if (!d || !t || d === t || moved.some((x) => x.drafted === d)) continue;
      const hit = after.find((c) => then.get(c.id) === d);
      moved.push({ drafted: d, now: t, means: label(after, id), wouldHit: hit ? label(after, hit.id) : null });
    }
  }

  const followed: Verdict["followed"] = [];
  for (const c of current) {
    if (touched.has(c.id) || !alive.has(c.id)) continue;
    for (const p of refPhrases(c.text)) {
      const [x, y] = [render(p, now), render(p, then, now)];
      if (x !== y && !y.includes("[deleted]")) followed.push({ number: then.get(c.id)!, before: x, after: y });
    }
  }

  found.sort((x, y) => weight(y.level) - weight(x.level));
  const worst = found[0]?.level;
  const unchanged = after.length === current.length && after.every((c, i) => c.id === current[i].id && c.text === current[i].text);
  const status: Status = worst === "block" ? "blocked" : worst === "conflict" ? "conflict" : unchanged ? "done" : worst === "confirm" ? "confirm" : "ready";
  const lost = new Map(ops.flatMap((o) => [...numbers(at(o.base))]).filter(([id]) => !now.has(id)));
  return { status, findings: found, moved, followed, after, lost };
}

/** The few words around a reference, enough to recognise it. */
function phraseWith(text: string, id: string): string {
  const at = text.indexOf(`⟦${id}⟧`);
  const from = Math.max(0, text.lastIndexOf(" ", Math.max(0, at - 30)) + 1);
  const to = text.indexOf(" ", at + id.length + 26);
  return `${from > 0 ? "…" : ""}${text.slice(from, to < 0 ? undefined : to)}${to < 0 ? "" : "…"}`;
}

/** What is already wrong with a contract, before anyone redlines it. */
export function health(doc: Doc): string[] {
  const n = numbers(doc);
  const out: string[] = [];
  for (const c of doc) {
    const where = n.get(c.id) ? `Clause ${n.get(c.id)}` : quote(label(doc, c.id));
    for (const r of new Set(looseRefs(c.text))) out.push(`${where} points to clause ${r}, which does not exist.`);
    for (const m of mismatches(c.text)) out.push(`${where}: words and figures disagree in ${quote(m)}.`);
  }
  for (const [t, where] of definitions(doc)) if (where.length > 1) out.push(`${quote(t)} is defined ${where.length} times, in clause ${where.map((id) => n.get(id)).join(" and ")}.`);
  return out;
}
