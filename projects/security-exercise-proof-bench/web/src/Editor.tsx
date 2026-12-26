import { useState } from "react";
import { Sql } from "./Findings";
import { FEATURES, freshId, list, type Case, type Exercise, type Report } from "./model";

function Values({ label, value, set }: { label: string; value: string[]; set: (v: string[]) => void }) {
  const [text, setText] = useState(value.join("\n"));
  return <label>{label}<textarea rows={Math.min(4, value.length + 1)} value={text}
    onChange={(e) => { setText(e.target.value); set(list(e.target.value)); }} /></label>;
}

const KIND = { attack: "attack", harmless: "harmless", edge: "built" };

export function Editor({ ex, report, edit, run, busy, dirty, editing, setEditing }: {
  ex: Exercise; report?: Report; edit: (ex: Exercise) => void; run: () => void; busy: boolean; dirty: boolean;
  editing: boolean; setEditing: (on: boolean) => void;
}) {
  const set = (p: Partial<Exercise>) => edit({ ...ex, ...p });
  const setCase = (id: string, p: Partial<Case>) => set({ cases: ex.cases.map((c) => (c.id === id ? { ...c, ...p } : c)) });
  const runsOn = (id: string, on: boolean) =>
    ({ checker: { ...ex.checker, runs_on: on ? [...ex.checker.runs_on, id] : ex.checker.runs_on.filter((x) => x !== id) } });
  const drop = (id: string) => set({ cases: ex.cases.filter((c) => c.id !== id), ...runsOn(id, false) });
  const addLog = () => set({ cases: [...ex.cases, {
    id: freshId(ex), name: `My log ${ex.cases.length + 1}`, kind: "attack", story: "", csv: ex.csv, expected: ex.expected, limit: false }] });
  const says = (id: string) => report?.cases.find((c) => c.id === id);

  return (
    <section className="sheet">
      <div className="head">
        <h2>The draft</h2>
        <button onClick={() => setEditing(!editing)}>{editing ? "Stop editing" : "Edit the draft"}</button>
      </div>
      {ex.technique && <p className="small">{ex.technique}</p>}
      {editing ? <>
        <label>Title<input value={ex.title} maxLength={120} onChange={(e) => set({ title: e.target.value })} /></label>
        <label>Task for the learner<textarea rows={5} maxLength={3000} value={ex.task} onChange={(e) => set({ task: e.target.value })} /></label>
        <label>Model answer (SQLite)<textarea className="mono" rows={7} maxLength={4000} spellCheck={false} value={ex.solution}
          onChange={(e) => set({ solution: e.target.value })} /></label>
        <label>Name of the table<input value={ex.table} maxLength={41} onChange={(e) => set({ table: e.target.value })} /></label>
        <label>Lesson log (CSV, column names in the first line)<textarea className="mono" rows={6} spellCheck={false} value={ex.csv}
          onChange={(e) => set({ csv: e.target.value })} /></label>
        <Values label="What the learner should find in the lesson log, one per line" value={ex.expected} set={(expected) => set({ expected })} />
      </> : <>
        <h3>Task for the learner</h3><p className="task">{ex.task}</p>
        <h3>Model answer</h3><Sql text={ex.solution} />
      </>}

      <h3>The checker marks an answer right when</h3>
      <ul className="ticks">
        <li>it returns the same {ex.checker.columns ? "rows" : "values"} as the model answer on the lesson log</li>
        <li><label><input type="checkbox" checked={ex.checker.columns} onChange={(e) => set({ checker: { ...ex.checker, columns: e.target.checked } })} />
          the columns have the same names</label></li>
        <li><label><input type="checkbox" checked={ex.checker.order} onChange={(e) => set({ checker: { ...ex.checker, order: e.target.checked } })} />
          the rows have the same order</label></li>
        <li><label className="row">it contains this text
          <input value={ex.checker.contains.join(", ")} placeholder="nothing required" maxLength={200}
            onChange={(e) => set({ checker: { ...ex.checker, contains: e.target.value.split(/,\s*/).slice(0, 8).filter((x, i) => x || i > 0) } })} /></label></li>
      </ul>

      <h3>Other logs, with the right answer written by hand</h3>
      <ul className="logs">
        {ex.cases.map((c) => {
          const r = says(c.id);
          return (
            <li key={c.id}>
              <div className="logline"><b>{c.name}</b> <small className="tag">{KIND[c.kind]}</small>
                {r && <span className={r.passes ? "ok" : c.limit ? "" : "bad"}>
                  {r.passes ? "model answer is right" : c.limit ? "known limit, told to the learner" : `model answer ${r.says}`}</span>}</div>
              {c.story && !editing && <p>{c.story}</p>}
              <label><input type="checkbox" checked={ex.checker.runs_on.includes(c.id)} onChange={(e) => set(runsOn(c.id, e.target.checked))} />
                the checker uses it</label>
              <details>
                <summary>Lines and right answer</summary>
                {editing ? <>
                  <label>Name<input value={c.name} maxLength={120} onChange={(e) => setCase(c.id, { name: e.target.value })} /></label>
                  <label>What happens here<input value={c.story} maxLength={300} onChange={(e) => setCase(c.id, { story: e.target.value })} /></label>
                  <label>Kind<select value={c.kind} onChange={(e) => setCase(c.id, { kind: e.target.value as Case["kind"] })}>
                    <option value="attack">attack</option><option value="harmless">harmless</option><option value="edge">built</option></select></label>
                  <label>Lines (CSV)<textarea className="mono" rows={6} spellCheck={false} value={c.csv} onChange={(e) => setCase(c.id, { csv: e.target.value })} /></label>
                  <Values label="Right answer, one per line, empty for nothing" value={c.expected} set={(expected) => setCase(c.id, { expected })} />
                  <label><input type="checkbox" checked={c.limit} onChange={(e) => setCase(c.id, { limit: e.target.checked })} />
                    known limit: the lesson tells the learner that the query goes wrong here</label>
                  <button onClick={() => drop(c.id)}>Remove this log</button>
                </> : <><p>Right answer: <span className="mono">{c.expected.join(", ") || "nothing"}</span></p><pre className="sql">{c.csv}</pre></>}
              </details>
            </li>
          );
        })}
        {!ex.cases.length && <li>None yet. An answer that is right on one log only may still be wrong.</li>}
      </ul>
      <button disabled={ex.cases.length >= 10} onClick={() => { setEditing(true); addLog(); }}>Add a log</button>

      <details className="taught">
        <summary>Taught in earlier lessons: {ex.taught.length} of {FEATURES.length}</summary>
        <div className="grid">{FEATURES.map((f) => (
          <label key={f}><input type="checkbox" checked={ex.taught.includes(f)}
            onChange={(e) => set({ taught: e.target.checked ? [...ex.taught, f] : ex.taught.filter((x) => x !== f) })} />{f}</label>))}</div>
      </details>
      {dirty && <p><button className="main" disabled={busy} onClick={run}>Run the checks</button></p>}
    </section>
  );
}
