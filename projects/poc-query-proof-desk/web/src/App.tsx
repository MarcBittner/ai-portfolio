import { Fragment, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { DataSection } from "./DataSection";
import { isDate, loadDb, RELATIONS, TABLES } from "./engine/data";
import { resultRows, trace } from "./engine/evaluate";
import { parse, printExpr, printOperand, QueryError } from "./engine/lang";
import { nameOf, prove, type CaseResult, type Proof } from "./engine/proof";
import { findFix, type Fix } from "./engine/repair";
import { SCENARIOS, type Case } from "./engine/samples";
import { judge, list, proofSheet } from "./engine/verdict";
import { runWorkflow } from "./engine/workflow";
import { fresh, load, save, type State, type Work } from "./store";
import { WorkflowSection } from "./WorkflowSection";

const MAX_CASES = 60;
const go = (id: string) => {
  const el = document.getElementById(id);
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  el?.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  el?.focus({ preventScroll: true });
};

function place(text: string, pos: number): string {
  const before = text.slice(0, pos).split("\n");
  return `line ${before.length}, character ${before[before.length - 1].length + 1}`;
}

export function App() {
  const [state, setState] = useState<State>(load);
  const [focus, setFocus] = useState<string | null>(null);
  const [fix, setFix] = useState<Fix | null>(null);
  const [resets, setResets] = useState(0);
  useEffect(() => save(state), [state]);

  const scenario = SCENARIOS.find((s) => s.id === state.tab)!;
  const work = state.work[state.tab];
  const change = (part: Partial<Work>) => {
    setFix(null);
    setState((s) => ({ ...s, work: { ...s.work, [s.tab]: { ...s.work[s.tab], ...part } } }));
  };

  const loaded = useMemo(() => loadDb(state.csvs), [state.csvs]);
  const db = loaded.db!;
  const text = useDeferredValue(work.query);
  const result = useMemo(() => {
    try {
      const query = parse(text);
      return { query, proof: prove(query, db, state.date, work.cases), error: null };
    } catch (e) {
      if (!(e instanceof QueryError)) throw e;
      return { query: null, proof: null, error: `${e.message} (${place(text, e.pos)})` };
    }
  }, [text, db, state.date, work.cases]);
  const run = useMemo(() => {
    try {
      return result.query && { ok: runWorkflow(result.query, db, state.date, work.trigger), error: null };
    } catch (e) {
      if (!(e instanceof QueryError)) throw e;
      return { ok: null, error: e.message };
    }
  }, [result.query, db, state.date, work.trigger]);
  const verdict = result.proof && run?.ok ? judge(result.proof, run.ok, scenario) : null;

  const answer = (personId: string, expect: boolean) => {
    change({ cases: [...work.cases, { personId, expect, why: expect ? "Asked during the proof: the rule applies." : "Asked during the proof: the rule does not apply." }] });
    if (result.proof!.open.length === 1) setTimeout(() => go("verdict"), 0);
  };
  const reset = () => { setState(fresh()); setFix(null); setFocus(null); setResets((n) => n + 1); };
  const search = () => {
    if (!result.query) return;
    setFix(findFix(result.query, db, state.date, work.cases));
    setTimeout(() => go("fix"), 0);
  };

  const first = verdict?.blockers.map((b) => b.kind) ?? [];
  const next = result.error || run?.error ? { label: "Go to the query", act: () => go("query") }
    : first.includes("ask") ? { label: "Answer the open question", act: () => go("ask") }
    : first.includes("query") ? { label: "Find a fix", act: search }
    : first.includes("cases") ? { label: "Name a person", act: () => go("add") }
    : first.includes("workflow") ? { label: "Go to the workflow", act: () => go("workflow") }
    : { label: "Open the proof sheet", act: () => go("sheet") };

  return (
    <>
      <header className="top">
        <div>
          <h1>Prove the query before the demo</h1>
          <p>For solutions consultants who build a proof of concept on a low-code HR platform: find the people your query misses before the prospect does.</p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>

      <nav className="tabs" aria-label="What the prospect asked for">
        {SCENARIOS.map((s) => (
          <button key={s.id} aria-pressed={s.id === state.tab} onClick={() => { setState((x) => ({ ...x, tab: s.id })); setFix(null); setFocus(null); }}>{s.tab}</button>
        ))}
      </nav>

      <main>
        <section id="verdict" tabIndex={-1} className={`verdict ${verdict?.ready ? "ready" : ""}`} aria-live="polite">
          <h2>{result.error || run?.error ? "The query does not run" : verdict?.ready ? "Ready to show" : "Do not show this yet"}</h2>
          <ul>
            {result.error && <li>{result.error}</li>}
            {!result.error && run?.error && <li>{run.error}</li>}
            {verdict?.blockers.map((b) => <li key={b.text}>{b.text}</li>)}
            {verdict?.ready && <li>All {result.proof!.cases.length} named people come out right, once each, and the 30-day run ends with nothing in the wrong state.</li>}
          </ul>
          <button className="main" onClick={next.act}>{next.label}</button>
        </section>

        {fix && <FixPanel fix={fix} names={(ids) => list(ids.map((id) => nameOf(db.asOf(state.date).employees.get(id)!.fields, id)), 5)} use={() => { change({ query: fix.query }); setTimeout(() => go("verdict"), 0); }} close={() => setFix(null)} />}

        <div className="columns">
          <section>
            <h2>1. What the prospect asked for</h2>
            <textarea className="ask" aria-label="What the prospect asked for" rows={4} maxLength={1000} value={work.ask} onChange={(e) => change({ ask: e.target.value })} />
            <h2 id="query" tabIndex={-1}>2. Your query</h2>
            <textarea className="code" aria-label="Query" spellCheck={false} rows={Math.min(18, Math.max(8, work.query.split("\n").length + 1))} value={work.query} onChange={(e) => change({ query: e.target.value })} />
            {result.error && <p className="bad" role="alert">{result.error}</p>}
            {result.proof?.notes.map((n) => <p className="warn" key={n}>{n}</p>)}
            <div className="row">
              <label>Data as of <input type="date" value={state.date} min="2000-01-01" max="2099-12-31" onChange={(e) => { if (isDate(e.target.value) && e.target.value >= "2000-01-01" && e.target.value <= "2099-12-31") { setFix(null); setState((s) => ({ ...s, date: e.target.value })); } }} /></label>
              {work.query !== scenario.query && <button className="quiet" onClick={() => change({ query: scenario.query })}>Back to the first query</button>}
            </div>
            {result.proof && <Rows proof={result.proof} date={state.date} />}
            <details>
              <summary>Fields and words you can use</summary>
              {TABLES.map((t) => <p key={t}><b>{t}</b>: <code>{[...Object.keys(db.schema[t]), ...Object.keys(RELATIONS[t]).map((r) => `${r}.`)].join(", ")}</code></p>)}
              <p>Words: <code>AND, OR, NOT, =, !=, &lt;, &gt;, IN, LIKE, BETWEEN, IS NULL, EXISTS(reports WHERE ...), COUNT(reports WHERE ...), COALESCE(a, b), TODAY - 30</code></p>
              <p>A dot walks to a related record. Walking to a list, as in <code>reports.work_state</code>, joins it, so a person comes back once per matching record.</p>
            </details>
          </section>

          <section>
            <h2 id="people" tabIndex={-1}>3. People the prospect named</h2>
            {result.proof
              ? <Cases proof={result.proof} date={state.date} focus={focus} setFocus={setFocus} remove={(id) => change({ cases: work.cases.filter((c) => c.personId !== id) })} />
              : <p className="warn">Repair the query to see who it finds.</p>}
            {result.proof && result.proof.open.length > 0 && (
              <div className="asks" id="ask" tabIndex={-1}>
                <h3>Ask the prospect</h3>
                {result.proof.open.slice(0, 5).map((o) => (
                  <div className="question" key={o.id}>
                    <p><b>{o.name}</b>: {o.blanks.length ? `${o.blanks.join(" and ")} ${o.blanks.length === 1 ? "is" : "are"} blank` : "a missing record decides the answer"}, so the query cannot tell. For now it {o.listed ? "lists" : "leaves out"} {o.name} without a word. Does the rule apply here?</p>
                    <button onClick={() => answer(o.id, true)}>Yes, list {o.name.split(" ")[0]}</button>
                    <button onClick={() => answer(o.id, false)}>No, leave {o.name.split(" ")[0]} out</button>
                  </div>
                ))}
                {result.proof.open.length > 5 && <p>And {result.proof.open.length - 5} more after these.</p>}
              </div>
            )}
            {result.proof && result.proof.untested.length > 0 && (
              <div className="untested">
                <h3>Conditions nobody tests</h3>
                {result.proof.untested.map((u) => (
                  <p key={u.text}><code>{u.text}</code>: all named people stay right without it. {u.example ? `Ask about ${result.proof!.people.find((p) => p.id === u.example)!.name}, whose answer depends on it.` : "Nobody in this data depends on it today."}</p>
                ))}
              </div>
            )}
            {result.proof && <AddCase key={`${state.tab}-${resets}`} people={[...db.asOf(state.date).employees.values()].map((e) => ({ id: e.id, name: nameOf(e.fields, e.id) }))} cases={work.cases} proof={result.proof} date={state.date} add={(c) => change({ cases: [...work.cases, c] })} />}
          </section>
        </div>

        <WorkflowSection run={run?.ok ?? null} trigger={work.trigger} setTrigger={(trigger) => change({ trigger })} scenario={scenario} back={() => go("verdict")} />

        <section id="sheet" tabIndex={-1}>
          <h2>5. Proof sheet for the prospect</h2>
          {verdict ? <Sheet text={proofSheet(work.ask, work.query, state.date, work.trigger, scenario, result.proof!, run!.ok!, verdict)} /> : <p className="warn">Repair the query first.</p>}
        </section>

        <DataSection key={resets} csvs={state.csvs} notices={loaded.notices} use={(csvs) => {
          const ids = loadDb(csvs).db!.asOf(state.date).employees;
          setFix(null);
          setFocus(null);
          let dropped = 0;
          const kept = Object.fromEntries(Object.entries(state.work).map(([k, w]) => {
            const cases = w.cases.filter((c) => ids.has(c.personId));
            dropped += w.cases.length - cases.length;
            return [k, { ...w, cases }];
          }));
          setState((s) => ({ ...s, csvs, work: kept }));
          return dropped;
        }} />
      </main>
      <footer>The people and records here are invented. What you type or paste stays in this browser tab and is not sent to the server.</footer>
    </>
  );
}

function FixPanel({ fix, names, use, close }: { fix: Fix; names: (ids: string[]) => string; use: () => void; close: () => void }) {
  return (
    <section className="fix" id="fix" tabIndex={-1}>
      <h2>{fix.passes ? (fix.edits.length ? `${fix.edits.length} ${fix.edits.length === 1 ? "edit makes" : "edits make"} every named person come out right` : "The query already passes") : "No fix found"}</h2>
      {!fix.passes && <p>{fix.stillWrong.length ? `The closest version still gets ${names(fix.stillWrong)} wrong.` : `The named people come out right, but ${names(fix.stillTwice)} ${fix.stillTwice.length === 1 ? "is" : "are"} still on the list more than once.`} Change the query by hand, or check that the answers do not contradict each other.</p>}
      <div className="columns">
        <ol>{fix.edits.map((e, i) => <li key={i} className={e.exception ? "warn" : ""}>{e.text}</li>)}</ol>
        <pre>{fix.query}</pre>
      </div>
      <p>{fix.alsoChanged.length
        ? `Also changes for people nobody named: ${fix.alsoChanged.slice(0, 5).map((p) => `${p.name} is now ${p.listed ? "on" : "off"} the list`).join(", ")}${fix.alsoChanged.length > 5 ? ` and ${fix.alsoChanged.length - 5} more` : ""}.`
        : "Nobody else's answer changes."} Queries tried: {fix.tried}.</p>
      {fix.rival && <p className="warn">Another fix of the same size also passes, but disagrees about {names(fix.rival.differs)}. Ask the prospect about them before you choose.</p>}
      {fix.edits.length > 0 && <button className="main" onClick={use}>Use this query</button>}
      <button onClick={close}>Close</button>
    </section>
  );
}

function Rows({ proof, date }: { proof: Proof; date: string }) {
  const total = proof.people.reduce((n, p) => n + p.rows, 0);
  const people = proof.people.filter((p) => p.listed).length;
  const rows = resultRows(proof.compiled, proof.compiled.db.asOf(date), 50);
  return (
    <details>
      <summary>The query returns {total} {total === 1 ? "row" : "rows"} for {people} {people === 1 ? "person" : "people"}</summary>
      <div className="scroll">
        <table>
          <thead><tr>{proof.compiled.query.select.map((s, i) => <th key={i}>{printOperand(s)}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => <tr key={i}>{r.cells.map((c, j) => <td key={j}>{c || <i>blank</i>}</td>)}</tr>)}</tbody>
        </table>
      </div>
      {total > 50 && <p>The first 50 rows.</p>}
    </details>
  );
}

function Why({ proof, date, id }: { proof: Proof; date: string; id: string }) {
  const snap = proof.compiled.db.asOf(date);
  const steps = trace(proof.compiled, snap, snap.employees.get(id)!);
  const rows = proof.people.find((p) => p.id === id)!.rows;
  return (
    <div className="why">
      <ul>
        {steps.map((s, i) => (
          <li key={i} className={s.truth === null ? "unsure" : s.truth ? "yes" : "no"}>
            <b>{s.truth === null ? "cannot tell" : s.truth ? "met" : "not met"}</b>
            <span><code>{printExpr(s.expr)}</code><small>{s.seen.map((x) => x.text).join("; ")}</small></span>
          </li>
        ))}
      </ul>
      {rows > 1 && <p>{rows} joined records match, so this person comes back {rows} times.</p>}
      {proof.compiled.joins.length > 0 && rows < 2 && <p>The joined record that came closest is shown.</p>}
    </div>
  );
}

function Cases({ proof, date, focus, setFocus, remove }: { proof: Proof; date: string; focus: string | null; setFocus: (id: string | null) => void; remove: (id: string) => void }) {
  const state = (c: CaseResult) => (!c.pass ? "wrong" : c.rows > 1 ? "twice" : "right");
  if (!proof.cases.length) return <p className="warn">Nobody is named yet. Add people below, in the prospect's own words.</p>;
  return (
    <table className="cases">
      <thead><tr><th>Person</th><th>Prospect</th><th>Query</th><th><span className="sr">Remove</span></th></tr></thead>
      <tbody>
        {proof.cases.map((c) => (
          <Fragment key={c.personId}>
          <tr className={state(c)}>
            <td>
              <button className="person" aria-expanded={focus === c.personId} onClick={() => setFocus(focus === c.personId ? null : c.personId)}>{c.name}</button>
              <small>{c.why}</small>
            </td>
            <td>{c.expect ? "on" : "off"}</td>
            <td><b>{c.listed ? "on" : "off"}{c.rows > 1 ? ` x${c.rows}` : ""}</b><span className="mark">{state(c) === "right" ? "right" : state(c) === "twice" ? `${c.rows} rows` : "wrong"}</span></td>
            <td><button className="remove" aria-label={`Remove ${c.name}`} title="Remove" onClick={() => remove(c.personId)}>×</button></td>
          </tr>
          {focus === c.personId && <tr><td colSpan={4}><Why proof={proof} date={date} id={c.personId} /></td></tr>}
          </Fragment>
        ))}
      </tbody>
    </table>
  );
}

function AddCase({ people, cases, proof, date, add }: { people: { id: string; name: string }[]; cases: Case[]; proof: Proof; date: string; add: (c: Case) => void }) {
  const [id, setId] = useState("");
  const [why, setWhy] = useState("");
  const free = people.filter((p) => !cases.some((c) => c.personId === p.id));
  const chosen = free.some((p) => p.id === id) ? id : "";
  const person = proof.people.find((p) => p.id === chosen);
  const put = (expect: boolean) => { add({ personId: chosen, expect, why: why.trim() || "No reason given." }); setId(""); setWhy(""); };
  return (
    <div className="add" id="add" tabIndex={-1}>
      <h3>Check somebody else</h3>
      {cases.length >= MAX_CASES ? <p>{MAX_CASES} named people is the most this page takes.</p> : <>
        <select aria-label="Person" value={chosen} onChange={(e) => setId(e.target.value)}>
          <option value="">Choose a person</option>
          {free.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        {person && <>
          <p>{person.name} is {person.listed ? "on" : "off"} the list today.</p>
          <Why proof={proof} date={date} id={chosen} />
          <input aria-label="Reason" placeholder="What the prospect said about this person" maxLength={200} value={why} onChange={(e) => setWhy(e.target.value)} />
          <div className="row"><button onClick={() => put(true)}>Should be on the list</button><button onClick={() => put(false)}>Should be off the list</button></div>
        </>}
      </>}
    </div>
  );
}

function Sheet({ text }: { text: string }) {
  const box = useRef<HTMLTextAreaElement>(null);
  const [said, setSaid] = useState("");
  useEffect(() => setSaid(""), [text]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied.");
    } catch {
      box.current!.select();
      setSaid("The browser refused to copy. The text is selected, press Ctrl+C.");
    }
  };
  return (
    <>
      <textarea ref={box} className="sheet" aria-label="Proof sheet" readOnly rows={18} value={text} />
      <div className="row"><button onClick={copy}>Copy proof sheet</button><span role="status">{said}</span></div>
    </>
  );
}
