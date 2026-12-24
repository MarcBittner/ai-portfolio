"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { align } from "@/lib/engine/align";
import { evaluate, health } from "@/lib/engine/evaluate";
import { applyFix, reword } from "@/lib/engine/fix";
import { idsByNumber, numbers } from "@/lib/engine/numbering";
import { parseContract } from "@/lib/engine/parse";
import { prepare } from "@/lib/engine/prepare";
import { render } from "@/lib/engine/refs";
import { definitions } from "@/lib/engine/terms";
import type { Doc, DraftOp, Op } from "@/lib/engine/types";
import { verdictView } from "@/lib/engine/verdict-view";
import { FIRST_DRAFT, seedVersions } from "@/lib/seed";
import { Bar } from "./Bar";
import { Checks, STATUS } from "./Checks";
import { choices } from "./Desk";
import { overlay, Paper } from "./Paper";

const MAX = 200_000;

function asText(doc: Doc): string {
  const n = numbers(doc);
  return doc.map((c) => [n.get(c.id) && `${n.get(c.id)}${c.depth === 1 ? "." : ""}`, c.heading, render(c.text, n)].filter(Boolean).join(" ")).join("\n");
}
const views = (doc: Doc) => {
  const n = numbers(doc);
  return doc.map((c) => ({ id: c.id, depth: c.depth, number: n.get(c.id)!, heading: c.heading, text: render(c.text, n) }));
};

interface Loaded {
  base: Doc;
  current: Doc;
  notes: string[];
  twoVersions: boolean;
}

/** Runs the engine in this tab. Nothing typed here is sent anywhere. */
export function OwnContract() {
  const [now, setNow] = useState("");
  const [before, setBefore] = useState("");
  const [got, setGot] = useState<Loaded | null>(null);
  const [say, setSay] = useState("");
  const [kind, setKind] = useState<DraftOp["kind"]>("replace");
  const [clause, setClause] = useState("");
  const [find, setFind] = useState("");
  const [words, setWords] = useState("");
  const [why, setWhy] = useState("");
  const [change, setChange] = useState<{ ops: Op[]; own: boolean } | null>(null);
  const [landed, setLanded] = useState(0);
  /** The texts behind `got`. When the fields say something else, the change would be checked against an old contract. */
  const [source, setSource] = useState({ now: "", before: "" });
  const result = useRef<HTMLElement>(null);
  const stale = Boolean(got) && (source.now !== now || source.before !== before);

  const at = (v: number) => (v === 1 ? got!.base : got!.current);
  const verdict = useMemo(() => {
    if (!got || !change) return null;
    const v = evaluate({ ops: change.ops, instruction: change.own ? "" : why, at: (n) => (n === 1 ? got.base : got.current), current: got.current });
    return { raw: v, view: verdictView(v, change.ops, got.current) };
  }, [got, change, why]);
  const problems = useMemo(() => (got ? health(got.current) : []), [got]);

  const attempt = (fn: () => void) => {
    setSay("");
    try {
      fn();
    } catch (e) {
      setSay(e instanceof Error ? e.message : "That did not work.");
    }
  };
  const read = (a = now, b = before) => attempt(() => {
    if (a.length > MAX || b.length > MAX) throw new Error("Paste at most 200,000 characters per version.");
    const cur = parseContract(a);
    if (!cur.doc.some((c) => c.depth)) throw new Error("No numbered clause was found. Start each clause on its own line with its number, like 4.2.");
    const old = b.trim() ? parseContract(b) : null;
    if (old && !old.doc.some((c) => c.depth)) throw new Error("The earlier version has no numbered clause.");
    setGot({ base: old?.doc ?? cur.doc, current: old ? align(old.doc, cur.doc) : cur.doc, notes: cur.notes, twoVersions: Boolean(old) });
    setSource({ now: a, before: b });
    setChange(null);
    setLanded(0);
  });
  const example = () => {
    const a = asText(seedVersions()[3].doc);
    setNow(a);
    setBefore(FIRST_DRAFT);
    read(a, FIRST_DRAFT);
    setKind("replace");
    setClause("7.5");
    setFind("Clauses 5, 6 and 7.4");
    setWords("Clauses 5, 6.2, 6.4 and 7.4");
    setWhy("Only two of the liability clauses should survive.");
  };
  const file = async (f: File | undefined, set: (s: string) => void) => {
    if (!f) return;
    if (f.size > MAX * 4 || !/\.(txt|md)$/i.test(f.name)) return setSay("Choose a plain text file (.txt or .md) of at most 200,000 characters.");
    set(await f.text());
  };
  const check = () => attempt(() => {
    const op: DraftOp = kind === "replace" ? { kind, clause, find, replace: words } : kind === "delete" ? { kind, clause } : { kind, after: clause, heading: "", text: words };
    setChange({ ops: prepare(got!.base, 1, [op]), own: false });
  });
  // A verdict belongs to the words it was given for.
  const typed = (set: (s: string) => void) => (s: string) => { set(s); setChange(null); };
  const checked = Boolean(change);
  useEffect(() => {
    if (checked) result.current?.scrollIntoView({ block: "start" });
  }, [checked]);
  const revised = (fn: () => Op[], own: boolean) => attempt(() => setChange({ ops: fn(), own: own || change!.own }));
  const ctx = () => ({ at, current: got!.current, version: 2 });

  const numbersOfBase = got ? [...idsByNumber(got.base).keys()] : [];
  const current = got ? views(got.current) : [];

  return (
    <>
      <Bar here="own" />
      <main>
        <section className="top one">
          <h1>Will this change survive the version it lands on?</h1>
          <p>Paste a contract with numbered clauses. The checks run in this browser tab, and nothing you paste leaves it.</p>
        </section>
        <div className="own">
          <form onSubmit={(e) => { e.preventDefault(); read(); }}>
            <label>Contract as it is now
              <textarea rows={9} value={now} onChange={(e) => setNow(e.target.value)} placeholder={"1. Payment\n1.1 The Customer shall pay within thirty (30) days."} />
            </label>
            <input type="file" accept=".txt,.md" aria-label="Contract as it is now, from a file" onChange={(e) => file(e.target.files?.[0], setNow)} />
            <label>Version the change was drafted on, if it was an earlier one
              <textarea rows={5} value={before} onChange={(e) => setBefore(e.target.value)} />
            </label>
            <input type="file" accept=".txt,.md" aria-label="Earlier version, from a file" onChange={(e) => file(e.target.files?.[0], setBefore)} />
            <div className="row">
              <button type="submit" className="main" disabled={!now.trim()}>Read contract</button>
              <button type="button" onClick={example}>Load an example</button>
            </div>
          </form>

          {got && (
            <form onSubmit={(e) => { e.preventDefault(); check(); }}>
              <div className="row">
                <label>Change
                  <select value={kind} onChange={(e) => { setKind(e.target.value as DraftOp["kind"]); setChange(null); }}>
                    <option value="replace">Replace words</option><option value="delete">Delete clause</option><option value="insert">Add clause after</option>
                  </select>
                </label>
                <label>Clause{got.twoVersions ? " (number in the earlier version)" : ""}
                  <input list="numbers" value={clause} onChange={(e) => typed(setClause)(e.target.value)} required />
                </label>
                <datalist id="numbers">{numbersOfBase.map((n) => <option key={n} value={n} />)}</datalist>
              </div>
              {kind === "replace" && <label>Words to replace<textarea rows={2} value={find} onChange={(e) => typed(setFind)(e.target.value)} required /></label>}
              {kind !== "delete" && <label>New words<textarea rows={4} value={words} onChange={(e) => typed(setWords)(e.target.value)} required={kind === "insert"} /></label>}
              <label>What was asked for (optional: turns on the check for figures and duties nobody asked for)
                <input value={why} onChange={(e) => typed(setWhy)(e.target.value)} />
              </label>
              <button type="submit" className="main" disabled={stale}>Check this change</button>
              {stale && <p className="hint">The contract text was changed. Press Read contract first.</p>}
            </form>
          )}
        </div>
        <p className={`say ${say ? "bad" : "none"}`} role="status">{say}</p>

        {got && (
          <div className="desk two">
            <section className="sheet" aria-label="Checks" ref={result}>
              {verdict ? (
                <>
                  <h2>Your change</h2>
                  <p className={`status ${verdict.view.status}`}>{STATUS[verdict.view.status]}</p>
                  <Checks
                    key={verdict.view.findings.map((f) => f.key).join()} verdict={verdict.view} clauses={choices(current)} terms={[...definitions(got.current).keys()]} busy={false} landLabel="Put it in the contract"
                    act={{
                      land: () => {
                        const text = asText(verdict.raw.after);
                        setNow(text);
                        setSource({ now: text, before: "" });
                        setGot({ ...got, base: verdict.raw.after, current: verdict.raw.after, notes: [], twoVersions: false });
                        setBefore("");
                        setChange(null);
                        setLanded(landed + 1);
                      },
                      fix: (f, target) => revised(() => applyFix({ ops: change!.ops, fix: f.fix!, target, ...ctx() }), false),
                      words: (id, text) => revised(() => reword(change!.ops, id, text, ctx()), true),
                      dismiss: () => setChange(null),
                    }}
                  />
                </>
              ) : (
                <>
                  <h2>{landed ? "Your change is in" : "What the contract looks like today"}</h2>
                  {landed > 0 && <p>“Contract as it is now” holds the new text, with clause numbers and references updated. Copy it from there.</p>}
                  <p>{current.filter((c) => c.number).length} numbered clauses, {definitions(got.current).size} defined terms.</p>
                  {problems.length ? <ul>{problems.slice(0, 30).map((p) => <li key={p}>{p}</li>)}</ul> : <p>Every internal reference points to a clause that exists, and words and figures agree.</p>}
                  {got.notes.length > 0 && <><h4>How it was read</h4><ul>{got.notes.slice(0, 20).map((p) => <li key={p}>{p}</li>)}</ul></>}
                </>
              )}
            </section>
            <section className="doc" aria-label="Contract">
              <Paper title="Your contract" paras={overlay(current, verdict?.view.preview ?? [])} focus={verdict ? JSON.stringify(change!.ops).slice(0, 400) : ""} />
            </section>
          </div>
        )}
      </main>
    </>
  );
}
