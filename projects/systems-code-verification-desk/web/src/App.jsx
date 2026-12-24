import React, { useEffect, useState } from "react";

const LANG = { go: "Go", cpp: "C++", javascript: "JavaScript", python: "Python" };
const WORD = { pass: "PASS", fail: "FAIL", error: "COULD NOT RUN", accept: "Accept", reject: "Reject" };

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw new Error((data && typeof data.detail === "string" && data.detail) || `The server did not answer (${res.status}). Try again in a few seconds.`);
  return data;
}

function Layer({ r }) {
  return (
    <div className={`layer ${r.status}`}>
      <div className="row">
        <b>{r.name}</b>
        <span className={`badge ${r.status}`}>{WORD[r.status]}</span>
        <span className="muted">{r.ms} ms{r.cached ? ", earlier run" : ""}</span>
      </div>
      <p className="muted">{r.what}</p>
      <pre>{r.output}</pre>
    </div>
  );
}

function Review({ task, categories, state, update, addRecord, inDataset }) {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const { unit, verdict = "", category = "", rationale = "", result } = state;

  const call = async (label, fn) => {
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    }
    setBusy("");
  };

  return (
    <>
      <section className="card">
        <h2>{task.title} <span className="lang">{LANG[task.language]}</span></h2>
        <p>{task.prompt}</p>
        <h3>AI answer under review</h3>
        <pre className="code">{task.candidate}</pre>
        <button disabled={!!busy} onClick={() => call("unit", async () => update({ unit: await api(`/api/tasks/${task.id}/unit`, null) }))}>
          {busy === "unit" ? "Running..." : "Run unit tests"}
        </button>
        {unit && <Layer r={unit} />}
      </section>

      <section className="card">
        <h3>Your evaluation</h3>
        <div className="row">
          <button className={verdict === "accept" ? "on" : "quiet"} onClick={() => update({ verdict: "accept", category: "none", result: null })}>Accept</button>
          <button className={verdict === "reject" ? "on" : "quiet"} onClick={() => update({ verdict: "reject", category: category === "none" ? "" : category, result: null })}>Reject</button>
          <select aria-label="Error category" value={category} disabled={verdict !== "reject"} onChange={(e) => update({ category: e.target.value, result: null })}>
            <option value="">Error category</option>
            {Object.entries(categories).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </div>
        <textarea aria-label="Rationale" placeholder="Rationale: what happens, when, and why (at least five words)" rows={3} value={rationale} onChange={(e) => update({ rationale: e.target.value, result: null })} />
        <button disabled={!!busy || !verdict || !category} onClick={() => call("verify", async () => update({ result: await api(`/api/tasks/${task.id}/verify`, { verdict, category, rationale }) }))}>
          {busy === "verify" ? "Running every layer..." : "Run full verification"}
        </button>
        {error && <p className="error">{error}</p>}
      </section>

      {result && (
        <section className="card">
          <h3>{result.truth ? `Verifier verdict: ${WORD[result.truth]}` : "The verifier could not decide: a layer did not run"}</h3>
          {result.truth && (
            <p className={result.verdict_matches && result.category_matches ? "good" : "bad"}>
              Your verdict {result.verdict_matches ? "agrees" : "disagrees"} and your category {result.category_matches ? "agrees" : `differs (expected ${categories[result.category]})`}.
            </p>
          )}
          <p>{result.why}</p>
          <div className="cols">
            <div><h4>AI answer</h4>{result.candidate.map((r) => <Layer key={r.layer} r={r} />)}</div>
            <div><h4>Corrected solution</h4>{result.corrected.map((r) => <Layer key={r.layer} r={r} />)}</div>
          </div>
          {result.diff && <><h4>Correction</h4><pre className="code">{result.diff}</pre></>}
          {result.record && (
            <button disabled={inDataset} onClick={() => addRecord(result.record)}>{inDataset ? "In the dataset" : "Add to dataset"}</button>
          )}
        </section>
      )}
    </>
  );
}

function Scoreboard() {
  const [board, setBoard] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async () => {
    setBusy(true);
    setError("");
    try {
      setBoard(await api("/api/scoreboard"));
    } catch (e) {
      setError(e.message);
    }
    setBusy(false);
  };
  return (
    <section className="card">
      <h2>How many passes can you trust?</h2>
      <p>Runs every AI answer and every correction. This shows the answers, so review a few tasks first.</p>
      <button disabled={busy} onClick={run}>{busy ? "Running all tasks..." : "Run all tasks"}</button>
      {error && <p className="error">{error}</p>}
      {board && (
        <>
          <p className="headline">{board.false_passes} of {board.passed_tests} answers that pass their unit tests are wrong.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Task</th><th>Language</th><th>Unit tests only</th><th>Full verifier</th><th>Correction</th><th>Defect</th></tr></thead>
              <tbody>
                {board.rows.map((r) => (
                  <tr key={r.id}>
                    <td>{r.title}</td><td>{LANG[r.language]}</td>
                    {[r.tests_only, r.full, r.correction].map((v, i) => <td key={i}><span className={`badge ${v === "accept" ? "pass" : v ? "fail" : "error"}`}>{v ? WORD[v] : "no result"}</span></td>)}
                    <td>{r.category}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

function Dataset({ records, clear }) {
  const jsonl = records.map((r) => JSON.stringify(r)).join("\n") + "\n";
  return (
    <section className="card">
      <h2>Dataset</h2>
      {!records.length && <p>No records yet. Review a task, then press Add to dataset.</p>}
      {!!records.length && (
        <>
          <div className="scroll">
            <table>
              <thead><tr><th>Task</th><th>Verdict</th><th>Your verdict</th><th>Your rationale</th></tr></thead>
              <tbody>{records.map((r) => <tr key={r.task_id}><td>{r.task_id}</td><td>{WORD[r.verdict]}</td><td>{WORD[r.reviewer_verdict]}</td><td>{r.reviewer_rationale}</td></tr>)}</tbody>
            </table>
          </div>
          <div className="row">
            <a className="button" download="evaluations.jsonl" href={`data:application/x-ndjson;charset=utf-8,${encodeURIComponent(jsonl)}`}>Download JSONL</a>
            <button className="quiet" onClick={clear}>Clear</button>
          </div>
          <h4>First record</h4>
          <pre className="code">{JSON.stringify(records[0], null, 2)}</pre>
        </>
      )}
    </section>
  );
}

export default function App() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [view, setView] = useState("review");
  const [current, setCurrent] = useState(0);
  const [work, setWork] = useState({});
  const [records, setRecords] = useState([]);

  useEffect(() => {
    api("/api/tasks").then(setData).catch((e) => setError(e.message));
  }, []);

  if (!data) return <main><p>{error || "Loading..."}</p></main>;
  const task = data.tasks[current];
  return (
    <main>
      <header>
        <h1>Systems code verification desk</h1>
        <p>AI-written Go, C++, JavaScript and Python that passes its unit tests. Judge it, give your reason, then let race detectors, sanitizers and budgets check you.</p>
        <nav className="row">
          {[["review", "Review"], ["board", "Scoreboard"], ["data", `Dataset (${records.length})`]].map(([k, v]) => (
            <button key={k} className={view === k ? "on" : "quiet"} onClick={() => setView(k)}>{v}</button>
          ))}
        </nav>
      </header>
      {view === "review" && (
        <>
          <nav className="tasks">
            {data.tasks.map((t, i) => (
              <button key={t.id} className={i === current ? "on" : "quiet"} onClick={() => setCurrent(i)}>{t.title} <small>{LANG[t.language]}</small></button>
            ))}
          </nav>
          <Review
            key={task.id}
            task={task}
            categories={data.categories}
            state={work[task.id] || {}}
            update={(patch) => setWork((w) => ({ ...w, [task.id]: { ...w[task.id], ...patch } }))}
            addRecord={(r) => setRecords((all) => [...all.filter((x) => x.task_id !== r.task_id), r])}
            inDataset={records.some((r) => r.task_id === task.id && r.reviewer_rationale === (work[task.id]?.rationale || "").trim())}
          />
        </>
      )}
      {view === "board" && <Scoreboard />}
      {view === "data" && <Dataset records={records} clear={() => setRecords([])} />}
    </main>
  );
}
