import { useEffect, useRef, useState } from "react";
import Detail from "./Detail";
import Setup from "./Setup";
import { CALLS, EMPTY, addPassage, change, follow, isOpen, lines, nextId, nextProblem, percent, usable, verdictLine } from "./logic";
import type { Entry, Matter, Result } from "./types";

const KEPT = "exhibit-check-matter";

async function ask<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal } : { signal })
    .catch((e) => { if (e.name === "AbortError") throw e; throw new Error("The server did not answer. Your work is still on this page."); });
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.detail ?? "The server did not answer. Your work is still on this page.");
  return data as T;
}

function restore(): Matter | null {
  try { return usable(JSON.parse(sessionStorage.getItem(KEPT) ?? "null")); } catch { return null; }
}

export default function App() {
  const [matter, setMatter] = useState<Matter | null>(restore);
  const [result, setResult] = useState<Result | null>(null);
  const [past, setPast] = useState<Matter[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [setup, setSetup] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [again, setAgain] = useState(0);
  const [memo, setMemo] = useState("");
  const [copied, setCopied] = useState(false);
  const detail = useRef<HTMLElement>(null);
  const memoBox = useRef<HTMLElement>(null);

  useEffect(() => {
    if (matter) return;
    ask<Matter>("/api/sample").then((m) => { setError(""); setMatter(m); }, (e) => setError(e.message));
  }, [matter, again]);

  useEffect(() => {
    if (!matter) return;
    try { sessionStorage.setItem(KEPT, JSON.stringify(matter)); } catch { /* too large to keep: the page still works */ }
    setMemo("");
    const stop = new AbortController();
    const wait = setTimeout(() => {
      ask<Result>("/api/check", matter, stop.signal).then((r) => { setError(""); setResult(r); }, (e) => { if (e.name !== "AbortError") setError(e.message); });
    }, 120);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [matter, again]);

  if (!matter || !result) {
    return <main><p role="status">{error || "Reading the exhibit…"}</p>{error && (
      <div className="btns">
        <button onClick={() => { setError(""); setAgain(again + 1); }}>Try again</button>
        {matter && <button onClick={() => { setError(""); setMatter(null); }}>Start again with the sample</button>}
      </div>)}</main>;
  }

  const update = (m: Matter, say = "") => { setPast((p) => [...p.slice(-29), matter]); setMatter(m); setNote(say); };
  const undo = () => { setMatter(past[past.length - 1]); setPast(past.slice(0, -1)); setNote("The last change is undone."); };
  const show = (id: string | null) => {
    setOpen(id); setNote("");
    if (id) setTimeout(() => detail.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 30);
  };
  const reset = async () => {
    try {
      const m = await ask<Matter>("/api/sample");
      setPast([]); setOpen(null); setSetup(false); setNote(""); setMatter(m); window.scrollTo({ top: 0 });
    } catch (e) { setError((e as Error).message); }
  };
  const write = async () => {
    try {
      const r = await ask<{ text: string }>("/api/memo", matter);
      setMemo(r.text); setCopied(false); setError("");
      setTimeout(() => memoBox.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 30);
    } catch (e) { setError((e as Error).message); }
  };

  const t = result.totals;
  const next = nextProblem(result, open ?? undefined);
  const entry = matter.entries.find((e) => e.id === open);
  const found = result.entries.find((e) => e.id === open);
  const passage = result.passages.find((p) => p.id === (found?.passage ?? open));
  const missing = result.missing.map((id) => result.passages.find((p) => p.id === id)!);
  const bar: [string, number, string][] = [
    ["stands", t.left, "can be defended"], ["public", t.public, "from a public source"],
    ["before", t.before, "accused side had already"], ["thin", t.thin, "too thin"], ["none", t.accused - t.matched, "no match"],
  ];
  const fresh = (): Entry => ({
    id: nextId(matter), what: "", call: "copied", reason: "",
    ours: { file: matter.ours[0].name, lines: [1, 1] }, theirs: { file: matter.theirs[0].name, lines: [1, 1] },
  });

  return (
    <main>
      <header className="bar">
        <strong className="brand">Code copying exhibit check</strong>
        <div className="btns">
          <button onClick={() => { setSetup(!setup); }}>{setup ? "Close the files" : "Use your own code"}</button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <h1>Would this code exhibit survive cross-examination?</h1>
      <p className="lead">
        You sign off an analyst's source code comparison before it goes to counsel. This tests each "copied" call against public sources,
        dates and common code, and finds shared code the analyst missed.
      </p>
      {error && <p className="error" role="alert">{error} <button onClick={() => { setError(""); setAgain(again + 1); }}>Try again</button></p>}

      <section className="answer">
        <div>
          <h2>{verdictLine(result, matter)}</h2>
          {next && !open && <button className="main" onClick={() => show(nextProblem(result))}>Open the first problem</button>}
          {!next && matter.entries.length > 0 && <button className="main" onClick={write}>Write the memo</button>}
          {next && open && <button className="main" onClick={() => show(next)}>Go to the next problem</button>}
        </div>
        <div>
          <p className="numbers">A plain comparison says <b>{percent(t.matched, t.accused)}%</b> of the accused code matches. You can defend <b className="gold">{percent(t.left, t.accused)}%</b>.</p>
          <div className="stack" role="img" aria-label={bar.map(([, n, w]) => `${n} lines ${w}`).join(", ")}>
            {bar.map(([k, n]) => n > 0 && <span key={k} className={`b-${k}`} style={{ flexGrow: n }} />)}
          </div>
          <ul className="legend">{bar.map(([k, n, w]) => <li key={k}><i className={`b-${k}`} /> {n} {n === 1 ? "line" : "lines"} {w}</li>)}</ul>
        </div>
      </section>

      {setup && <Setup matter={matter} update={update} startEmpty={() => { update({ ...EMPTY }, "The sample is gone. Add code for both sides."); setOpen(null); }} />}

      <section>
        <div className="bar">
          <h2>The exhibit{matter.entries.length > 0 && `: ${matter.entries.length} ${matter.entries.length === 1 ? "entry" : "entries"}`}</h2>
          <div className="btns">
            {past.length > 0 && <button onClick={undo}>Undo</button>}
            {matter.ours.length > 0 && matter.theirs.length > 0 &&
              <button onClick={() => { const e = fresh(); update({ ...matter, entries: [...matter.entries, e] }); show(e.id); }}>Add an entry by hand</button>}
          </div>
        </div>
        {!matter.entries.length && !missing.length && <p>Nothing here yet. Add code for both sides, and shared passages show up in this list.</p>}
        {(matter.entries.length > 0 || missing.length > 0) && (
          <div className="scroll">
            <table className="exhibit">
              <thead><tr><th>Entry</th><th>What the code does</th><th>Claimant's code</th><th>Accused code</th><th>Analyst's call</th><th>This check</th></tr></thead>
              <tbody>
                {matter.entries.map((e) => {
                  const f = result.entries.find((x) => x.id === e.id);
                  return (
                    <tr key={e.id} className={open === e.id ? "sel" : ""}>
                      <td data-label="Entry">{e.id}</td>
                      <td data-label="Code"><button className="link" onClick={() => show(e.id)}>{e.what || "No description yet"}</button></td>
                      <td data-label="Claimant">{e.ours.file}<small>{lines(e.ours.lines)}</small></td>
                      <td data-label="Accused">{e.theirs.file}<small>{lines(e.theirs.lines)}</small></td>
                      <td data-label="Call">{CALLS[e.call]}</td>
                      <td data-label="Check">{f && <><span className={`tag ${isOpen(f) ? "bad" : f.status === "overruled" ? "warn" : "ok"}`}>{f.head}</span><small>{f.finding !== "stands" || f.status !== "holds" ? reasonFor(f.status, f.finding) : ""}</small></>}</td>
                    </tr>
                  );
                })}
                {missing.map((p) => (
                  <tr key={p.id} className={open === p.id ? "sel" : ""}>
                    <td data-label="Entry">–</td>
                    <td data-label="Code"><button className="link" onClick={() => show(p.id)}>Shared passage that nobody cited</button></td>
                    <td data-label="Claimant">{p.ours.file}<small>{lines(p.ours.whole)}</small></td>
                    <td data-label="Accused">{p.theirs.file}<small>{lines(p.theirs.whole)}</small></td>
                    <td data-label="Call">None</td>
                    <td data-label="Check"><span className="tag bad">Missing</span><small>{p.marks.some((m) => m.kind === "swap") ? "the names were changed" : "shared marks"}</small></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {result.shortened && <p className="error">This code repeats itself so much that the search was cut short. Compare smaller parts.</p>}
      </section>

      {(entry || passage) && open && (
        <Detail key={open} box={detail} matter={matter} result={result} entry={entry} found={found} passage={passage} note={note}
          next={next && next !== open ? () => show(next) : null} close={() => show(null)} undo={past.length ? undo : null}
          follow={() => found && update(follow(matter, found), "Done. The exhibit is checked again.")}
          add={() => { if (passage) { const id = nextId(matter); update(addPassage(matter, passage)); setOpen(id); setNote(`Added as entry ${id}. Now say in one sentence what this code does.`); } }}
          edit={(part) => entry && update(change(matter, entry.id, part))}
          drop={() => { if (entry) { update({ ...matter, entries: matter.entries.filter((e) => e.id !== entry.id) }); setOpen(null); } }} />
      )}

      <section>
        <h2>What the check relies on</h2>
        <p className="small">Change one of these and the calls above are checked again.</p>
        <div className="rules">
          <label>First access of the accused side to the code
            <input type="date" max="9999-12-31" value={matter.access} onChange={(e) => update({ ...matter, access: e.target.value })} />
            <small>Accused code from before this day cannot come from ours.</small></label>
          <label>Shortest run that counts
            <select value={matter.min_run} onChange={(e) => update({ ...matter, min_run: Number(e.target.value) })}>
              {[...new Set([15, 25, 40, 60, matter.min_run])].sort((a, b) => a - b).map((n) => <option key={n} value={n}>{n} code tokens</option>)}
            </select>
            <small>A token is one name, number or sign. A short line has about ten.</small></label>
          <label>Marks a passage must carry
            <select value={matter.marks_needed} onChange={(e) => update({ ...matter, marks_needed: Number(e.target.value) })}>
              {[1, 2, 3, 4].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
            <small>Unusual numbers, invented names, wording, spelling mistakes, long order, swapped names. Three unusual numbers count as two.</small></label>
        </div>
        <h3>Public sources checked</h3>
        {matter.public.length === 0 && <p>None. A public origin would not show. Add sources under "Use your own code".</p>}
        {matter.public.map((p, i) => (
          <label key={p.name} className="check">
            <input type="checkbox" checked={p.on} onChange={(e) => update({ ...matter, public: matter.public.map((q, j) => (i === j ? { ...q, on: e.target.checked } : q)) })} />
            <span>{p.source || p.name} <small>({p.kind}, {p.name})</small></span>
          </label>
        ))}
      </section>

      <section ref={memoBox} className="anchor">
        <h2>The memo</h2>
        <div className="btns">
          <label className="inline">This exhibit is
            <select value={matter.whose} onChange={(e) => update({ ...matter, whose: e.target.value as Matter["whose"] })}>
              <option value="ours">ours, before it goes out</option><option value="other">the other side's, to rebut</option>
            </select></label>
          <button className="main" onClick={write} disabled={!matter.entries.length}>Write the memo</button>
          {memo && <button onClick={() => navigator.clipboard?.writeText(memo).then(() => setCopied(true), () => setError("The browser did not allow copying. Select the text instead."))}>{copied ? "Copied" : "Copy the text"}</button>}
        </div>
        {memo ? <pre className="memo">{memo}</pre> : <p className="small">A plain text for counsel, with the lines, the marks, the questions to expect and what is still open. Rules write it, no AI model.</p>}
      </section>
      <footer className="small">
        The sample files are invented. The server compares code in memory and stores none of it. Your work stays in this browser tab until you
        close it. This is not legal advice.
      </footer>
    </main>
  );
}

function reasonFor(status: string, finding: string): string {
  if (status === "narrow") return "cites the wrong lines";
  if (status === "restore") return "some lines are not public";
  if (status === "overruled") return "against the check";
  if (finding === "nothing") return "nothing matches there";
  return finding === "stands" ? "" : ({ public: "public source", before: "accused side had it already", thin: "common shape" } as Record<string, string>)[finding];
}
