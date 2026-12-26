import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused, type Change, type Checked, type Drafted, type Labelled, type OneDigit, type Repaired, type Sample, type Section, type Sentence } from "./api";
import { gapRows, grids, outdated, pieces, plural, ready, record, STAT, verdict } from "./view";

const KEY = "study-report-statement-check";
const SEEN = `${KEY}:checked`;
const keepSeen = (s: Set<string>) => { try { localStorage.setItem(SEEN, JSON.stringify([...s])); } catch { /* storage is off */ } };
const keptSeen = (): Set<string> => {
  try { const s = JSON.parse(localStorage.getItem(SEEN) ?? "[]"); return new Set(Array.isArray(s) ? s.filter((x) => typeof x === "string") : []); } catch { return new Set(); }
};
const keep = (s: Section) => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* storage is off: the page works until it is closed */ } };
const kept = (): Section | null => {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s && typeof s.tables === "string" && typeof s.text === "string" && typeof s.alpha === "number" ? s : null;
  } catch { return null; }
};

type Problem = { text: string; faults: string[] };

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [now, setNow] = useState<Section | null>(null);
  const [result, setResult] = useState<Checked | null>(null);
  const [old, setOld] = useState<Set<string>>(new Set());
  const [seen, setSeen] = useState<Set<string>>(keptSeen);
  const [changes, setChanges] = useState<Change[]>([]);
  const [said, setSaid] = useState("");
  const [busy, setBusy] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const [digit, setDigit] = useState<OneDigit | null>(null);
  const [labelled, setLabelled] = useState<Labelled | null>(null);
  const running = useRef(false);

  const run = useCallback(async (label: string, work: () => Promise<void>) => {
    if (running.current) return false;
    running.current = true;
    setBusy(label);
    setProblem(null);
    setSaid("");
    try { await work(); return true; }
    catch (e) { setProblem(e instanceof Refused ? { text: e.message, faults: e.faults } : { text: "Something went wrong on this page. Reload it to go on.", faults: [] }); return false; }
    finally { running.current = false; setBusy(""); }
  }, []);

  const mark = useCallback((s: Set<string>) => { setSeen(s); keepSeen(s); }, []);
  const show = useCallback(async (s: Section, before: Checked | null = null) => {
    const r = await call<Checked>("/api/check", s);
    setNow(s); setResult(r); keep(s); setDigit(null);
    setOld(outdated(before, r));
    setOpen(null);
    return r;
  }, []);

  const start = useCallback(() => run("Loading", async () => {
    const s = await call<Sample>("/api/sample");
    setSample(s);
    const mine = kept();
    const first = { tables: s.tables, text: s.text, alpha: 0.05 };
    if (!mine) mark(new Set());
    try { await show(mine ?? first); } catch (e) { if (!mine) throw e; mark(new Set()); await show(first); }
    setLabelled(await call<Labelled>("/api/trust"));
  }), [run, show, mark]);
  useEffect(() => { void start(); }, [start]);

  if (!now || !result || !sample) {
    return <main><h1>Can this study report section go to review?</h1>{problem ? <Trouble p={problem}><button onClick={start}>Try again</button></Trouble> : <p role="status">Loading the section and its tables.</p>}</main>;
  }

  const reset = () => run("Resetting", async () => { await show({ tables: sample.tables, text: sample.text, alpha: 0.05 }); mark(new Set()); setChanges([]); });
  const repair = () => run("Repairing", async () => {
    const r = await call<Repaired>("/api/repair", now);
    const kinds = r.changes.filter((c) => c.after);
    const model = kinds.filter((c) => c.by === "model").length;
    const gone = r.changes.length - kinds.length;
    setChanges(r.changes);
    setSaid([
      kinds.length ? `${plural(kinds.length, "sentence")} rewritten${model ? `: ${model} by ${r.name || "the model"}, ${kinds.length - model}` : ""} from the tables by fixed rules.` : "",
      gone ? `${plural(gone, "sentence")} taken out, because no table supports it.`.replace("it.", gone === 1 ? "it." : "them.") : "",
      r.added.length ? `${plural(r.added.length, "missing result")} added.` : "",
      r.why ? `No model was used${model ? " for the rest" : ""}: ${r.why}.` : "",
    ].filter(Boolean).join(" "));
    await show({ ...now, text: r.text });
  });
  const onNew = now.tables === sample.new_cut;
  const cut = () => run("Loading tables", async () => {
    const r = await show({ ...now, tables: onNew ? sample.tables : sample.new_cut }, result);
    setChanges([]);
    const again = r.sentences.filter((s) => seen.has(s.text)).length;
    mark(new Set());
    const stale = outdated(result, r).size;
    setSaid(`${onNew ? "The first tables are back." : "The new data cut is loaded. The text has not changed."} ${stale ? `${plural(stale, "sentence")} ${stale === 1 ? "was" : "were"} right before and ${stale === 1 ? "is" : "are"} out of date now.` : "No sentence went out of date."}${again ? ` What you checked yourself (${again}) needs another look.` : ""}`);
  });
  const draft = () => run("Writing", async () => {
    const d = await call<Drafted>("/api/draft", now);
    await show({ ...now, text: d.text });
    setChanges([]);
    mark(new Set());
    setSaid(d.by === "model" ? `Written by ${d.name}, then checked like any other text.` : `Written from the tables by fixed rules, because ${d.why}.`);
  });
  const good = ready(result, seen);
  const mineText = now.tables !== sample.tables && !onNew;

  return (
    <main>
      <header>
        <p className="kicker">Study report statement check · results section, invented diabetes trial</p>
        <button className="quiet" disabled={!!busy} onClick={reset}>Reset sample data</button>
      </header>
      <h1>Can this study report section go to review?</h1>
      <p className="lead">For the medical writer and the team behind an AI drafting tool. An AI draft can read well and still be wrong. This page compares each number, comparison and claim of significance with the source tables. Wording it cannot settle goes to a person.</p>

      <div className={`verdict ${good ? "good" : "bad"}`} aria-live="polite"><b>{good ? "Ready" : "Not yet"}</b><span>{verdict(result, seen)}</span></div>
      <div className="actions">
        <button disabled={!!busy || !(result.count.wrong || result.left_out.length)} onClick={repair}>{busy === "Repairing" ? "Repairing…" : "Repair what is wrong"}</button>
        {!mineText && <button className="quiet" disabled={!!busy} onClick={cut}>{onNew ? "Go back to the first tables" : "Load the new data cut"}</button>}
        <button className="quiet" disabled={!!busy} onClick={draft}>{busy === "Writing" ? "Writing…" : "Write a new draft"}</button>
      </div>
      {problem && <Trouble p={problem} />}
      {said && <p className="said" role="status">{said}</p>}

      <section>
        <h2>The section, sentence by sentence</h2>
        <p className="hint">Press a sentence to see its table. Green agrees with a cell, red goes against one, amber is for a person.</p>
        <ol className="sentences">
          {result.sentences.map((s, i) => (
            <Line key={`${i}:${s.text}`} s={s} result={result} stale={old.has(s.text)} seen={seen.has(s.text)} check={() => { const next = new Set(seen); if (!next.delete(s.text)) next.add(s.text); mark(next); }} open={open === i} toggle={() => setOpen(open === i ? null : i)} change={changes.find((c) => c.after && c.after.includes(s.text))} />
          ))}
        </ol>
        {changes.filter((c) => !c.after).map((c) => <p className="gone" key={c.before}><b>Taken out:</b> <s>{c.before}</s></p>)}
        {result.left_out.length > 0 && (
          <div className="gaps"><h3>Required results the section leaves out</h3>
            <ul>{gapRows(result.left_out).map((g) => <li key={g.measure}><b>{g.measure}</b>. {g.text}</li>)}</ul></div>
        )}
        <CopyRecord text={record(result, now.alpha, seen)} />
      </section>

      <section>
        <h2>How far can you trust this check?</h2>
        <p><b>One digit off.</b> This changes each table cell that a green sentence cites, one at a time, by one in its last digit. A good check stops passing the sentence.</p>
        <button className="quiet" disabled={!!busy} onClick={() => run("Testing", async () => setDigit(await call<OneDigit>("/api/trust", now)))}>{busy === "Testing" ? "Testing…" : "Test it on this section"}</button>
        {digit && <div role="status"><p>{digit.cells ? <><b>{digit.caught} of {digit.cells}</b> changed cells were noticed.</> : "No green sentence cites a cell yet."}</p>
          {digit.missed.length > 0 && <ul>{digit.missed.slice(0, 8).map((m) => <li key={m.cell}>Not noticed: {m.cell}, in "{m.text}"</li>)}</ul>}</div>}
        {labelled && <Trust l={labelled} />}
      </section>

      <Own key={`${now.text.length}:${now.tables.length}:${now.alpha}:${now.text}`} now={now} busy={!!busy} use={(s) => run("Checking", async () => { await show(s); mark(new Set()); setChanges([]); setSaid(s.text.trim() ? "Your text is checked." : ""); window.scrollTo({ top: 0 }); })} problem={problem} />
    </main>
  );
}

function Trouble({ p, children }: { p: Problem; children?: React.ReactNode }) {
  return <div className="error" role="alert"><p>{p.text}</p>{p.faults.length > 0 && <ul>{p.faults.map((f) => <li key={f}>{f}</li>)}</ul>}{children}</div>;
}

const TAG = { ok: "Agrees", wrong: "Wrong", unclear: "For a person", none: "For a person" };

function Line({ s, result, stale, seen, check, open, toggle, change }: { s: Sentence; result: Checked; stale: boolean; seen: boolean; check: () => void; open: boolean; toggle: () => void; change?: Change }) {
  const notes = [...new Set(s.findings.filter((f) => f.level !== "ok").map((f) => f.text))];
  const cited = new Map(s.findings.filter((f) => f.cell).map((f) => [f.cell, f.level]));
  const mine = s.level === "unclear" || s.level === "none";
  const tables = grids(result.cells, result.arms, s.measures);
  return (
    <li className={s.level}>
      <button className="line" aria-expanded={open} onClick={toggle}>
        <span className="tag">{stale ? "Out of date" : mine && seen ? "Checked by you" : TAG[s.level]}</span>
        <span className="text">{pieces(s).map((p, i) => (p.level ? <mark key={i} className={p.level}>{p.text}</mark> : <span key={i}>{p.text}</span>))}</span>
      </button>
      {notes.map((n) => <p className="why" key={n}>{n}</p>)}
      {s.level === "none" && <p className="why">No number or comparison to check.</p>}
      {mine && <button className="quiet mine" onClick={check}>{seen ? "Undo my check" : "I checked this myself"}</button>}
      {change && <p className="was">{change.by === "model" ? "Rewritten by the model and checked" : "Rewritten from the tables by fixed rules"}. It said: <s>{change.before}</s>{change.refused && <> A model's sentence was refused: <s>{change.refused}</s></>}</p>}
      {open && (tables.length ? tables.map((g) => (
        <div className="scroll" key={g.measure + g.visit}>
          <table>
            <caption>Table {g.table}. {g.measure}{g.visit ? `, ${g.visit}` : ""}. {g.population}.</caption>
            <thead><tr><th /> {result.arms.map((a) => <th key={a}>{a}</th>)}</tr></thead>
            <tbody>{g.rows.map((r) => <tr key={r.stat}><th>{STAT[r.stat]}</th>{r.cells.map((c, i) => <td key={i} className={c ? cited.get(c.id) ?? "" : ""}>{c ? c.shown + (c.stat === "pct" ? "%" : "") : ""}</td>)}</tr>)}</tbody>
          </table>
        </div>
      )) : <p className="why">No table belongs to this sentence.</p>)}
    </li>
  );
}

function CopyRecord({ text }: { text: string }) {
  const [state, setState] = useState("");
  useEffect(() => setState(""), [text]);
  const no = () => setState("This browser does not let the page copy. Open the record below and select it.");
  return (
    <div className="copy">
      <button className="quiet" onClick={() => (navigator.clipboard ? navigator.clipboard.writeText(text).then(() => setState("Copied."), no) : no())}>Copy the check record</button> <span role="status">{state}</span>
      <details><summary>Show the record</summary><pre>{text}</pre></details>
    </div>
  );
}

function Trust({ l }: { l: Labelled }) {
  const total = l.rows.reduce((a, r) => a + r.total, 0);
  return (
    <div>
      <p><b>{total} sentences labelled by hand.</b> They were written for the sample tables by the author of this check, so expect it to do worse on text from elsewhere. {l.fresh.faulty} faulty ones were written after the rules were fixed. {l.fresh.passed} of those passed.</p>
      <div className="scroll"><table className="trust">
        <thead><tr><th>What the sentence is</th><th>Total</th><th>Said wrong</th><th>To a person</th><th>Passed</th></tr></thead>
        <tbody>{l.rows.map((r) => <tr key={r.kind}><th>{r.good ? "Correct" : `Faulty: ${r.kind}`}</th><td>{r.total}</td><td className={r.good && r.wrong ? "wrong" : ""}>{r.wrong}</td><td>{r.person}</td><td className={!r.good && r.ok ? "wrong" : ""}>{r.ok}</td></tr>)}</tbody>
      </table></div>
      <p>Its mistakes:</p>
      <ul>{l.slips.map((s) => <li key={s.text}>{s.said === "ok" ? "Passed, though the tables do not say this" : "Called wrong, though it is right"}: "{s.text}"</li>)}</ul>
    </div>
  );
}

function Own({ now, busy, use, problem }: { now: Section; busy: boolean; use: (s: Section) => void; problem: Problem | null }) {
  const [text, setText] = useState(now.text);
  const [tables, setTables] = useState(now.tables);
  const [alpha, setAlpha] = useState(String(now.alpha));
  const a = Number(alpha);
  const bad = !(a >= 0.001 && a <= 0.2);
  return (
    <section>
      <h2>Check your own text</h2>
      <p className="hint">Edit the section, or paste another one with its tables. The text goes to the server to be checked and is not stored there. With a model connected, <b>Repair what is wrong</b> and <b>Write a new draft</b> also send it to that model. Do not paste real patient data.</p>
      <label>Section<textarea rows={9} value={text} maxLength={8000} onChange={(e) => setText(e.target.value)} /></label>
      <label>Tables, one cell a line. The words column lists what the text may call a result, with | between them. A yes under must makes the cell required.
        <textarea className="mono" rows={9} value={tables} maxLength={80000} spellCheck={false} onChange={(e) => setTables(e.target.value)} /></label>
      <label className="alpha">Significant below p = <input inputMode="decimal" value={alpha} maxLength={8} aria-invalid={bad} onChange={(e) => setAlpha(e.target.value)} />{bad && <small className="error"> Use a number from 0.001 to 0.2.</small>}</label>
      <button disabled={busy || bad} onClick={() => use({ text, tables, alpha: a })}>Check my text</button>
      {problem && <Trouble p={problem} />}
    </section>
  );
}
