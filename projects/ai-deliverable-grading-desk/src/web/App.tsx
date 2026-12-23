import { useEffect, useState } from "react";
import { places } from "../shared/checks.js";
import { CRITERIA, VERDICTS, type Criterion, type FeedbackRecord, type Finding, type Note, type Submission, type Task, type Verdict } from "../shared/types.js";
import { ArtifactView } from "./Artifact.js";

type LoadedTask = Task & { checks: Finding[] };

const blank = (taskId: string): Submission => ({
  taskId,
  decisions: {},
  dismissReasons: {},
  notes: [],
  scores: { accuracy: 0, quality: 0, usability: 0 },
  reasons: { accuracy: "", quality: "", usability: "" },
  verdict: "" as Verdict,
});
const emptyNote: Note = { where: "whole answer", criterion: "accuracy", severity: "major", comment: "", fix: "" };

async function call<T>(path: string, body?: unknown): Promise<{ ok: boolean; data: T }> {
  const res = await fetch(path, body === undefined ? undefined : { method: "POST", body: JSON.stringify(body) });
  return { ok: res.ok, data: (await res.json()) as T };
}

export function App() {
  const [tasks, setTasks] = useState<LoadedTask[]>([]);
  const [records, setRecords] = useState<FeedbackRecord[]>([]);
  const [taskId, setTaskId] = useState("sales-sheet");
  const [drafts, setDrafts] = useState<Record<string, Submission>>({});
  const [note, setNote] = useState<Note>(emptyNote);
  const [trial, setTrial] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [saved, setSaved] = useState<FeedbackRecord | null>(null);
  const [failed, setFailed] = useState("");

  const refresh = () => call<FeedbackRecord[]>("/api/records").then((r) => setRecords(r.data));
  useEffect(() => {
    call<LoadedTask[]>("/api/tasks")
      .then((r) => setTasks(r.data))
      .then(refresh)
      .catch(() => setFailed("The server did not answer. Reload the page."));
  }, []);

  const task = tasks.find((t) => t.id === taskId);
  if (failed) return <main>{failed}</main>;
  if (!task) return <main>Loading…</main>;
  const draft = drafts[taskId] ?? blank(taskId);
  const update = (change: Partial<Submission>) => {
    setDrafts({ ...drafts, [taskId]: { ...draft, ...change } });
    setErrors([]);
    setSaved(null);
  };
  const open = (id: string) => {
    setTaskId(id);
    setNote(emptyNote);
    setTrial("");
    setErrors([]);
    setSaved(null);
  };
  const flagged = new Set([...task.checks.map((c) => c.where), ...draft.notes.map((n) => n.where)]);
  const canTry = task.requirements.cells?.[note.where] !== undefined;

  const tryFix = async () => {
    const { ok, data } = await call<{ value: number; expected: number; matches: boolean; error?: string }>("/api/try-fix", {
      taskId,
      cell: note.where,
      formula: note.fix,
    });
    setTrial(!ok ? `Fix fails: ${data.error}` : data.matches ? `Fix works: gives ${data.value}, matching the source.` : `Fix is wrong: gives ${data.value}, source gives ${data.expected}.`);
  };
  const submit = async () => {
    const { ok, data } = await call<FeedbackRecord & { errors?: string[] }>("/api/records", draft);
    if (!ok) return setErrors(data.errors ?? ["Could not save the review."]);
    setDrafts({ ...drafts, [taskId]: blank(taskId) });
    setErrors([]);
    setSaved(data);
    await refresh();
  };

  return (
    <main>
      <header>
        <h1>AI deliverable grading desk</h1>
        <p>Check an AI assistant's spreadsheet, memo or slides against the source data, then write structured feedback a model can learn from. All data and answers are invented.</p>
      </header>
      <nav>
        {tasks.map((t) => (
          <button key={t.id} className={t.id === taskId ? "on" : ""} onClick={() => open(t.id)}>
            <strong>{t.title}</strong>
            <span>{t.tool}</span>
          </button>
        ))}
      </nav>

      <div className="grid">
        <div>
          <section className="card">
            <h2>What was asked</h2>
            <p>{task.request}</p>
            <div className="scroll">
              <table>
                <thead>
                  <tr>{task.source.headers.map((h) => <th key={h}>{h}</th>)}</tr>
                </thead>
                <tbody>
                  {task.source.rows.map((r) => (
                    <tr key={r[0]}>{r.map((v, i) => <td key={i}>{v}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="card">
            <h2>The AI answer</h2>
            <ArtifactView task={task} flagged={flagged} onPick={(where) => { setNote({ ...emptyNote, where }); setTrial(""); document.getElementById("note")?.scrollIntoView(); }} />
            {task.artifact.kind === "spreadsheet" && (
              <p><a href={`/api/tasks/${task.id}/sheet.csv`}>Download as CSV</a> to open it in Excel or Google Sheets.</p>
            )}
          </section>
        </div>

        <div>
          <section className="card">
            <h2>Automatic checks ({task.checks.length})</h2>
            {task.checks.map((c) => (
              <div key={c.id} className="check">
                <p><span className={`tag ${c.severity}`}>{c.severity} {c.criterion}</span> {c.message}</p>
                {(["confirmed", "dismissed"] as const).map((d) => (
                  <button key={d} className={draft.decisions[c.id] === d ? "on" : ""} onClick={() => update({ decisions: { ...draft.decisions, [c.id]: d } })}>
                    {d === "confirmed" ? "Confirm" : "Not a problem"}
                  </button>
                ))}
                {draft.decisions[c.id] === "dismissed" && (
                  <input aria-label={`Why ${c.where} is not a problem`} placeholder="Why is it not a problem?" value={draft.dismissReasons[c.id] ?? ""} onChange={(e) => update({ dismissReasons: { ...draft.dismissReasons, [c.id]: e.target.value } })} />
                )}
              </div>
            ))}
          </section>

          <section className="card" id="note">
            <h2>Your notes</h2>
            <p>Checks cannot judge tone, advice or clarity. Click a cell, paragraph or slide, or pick it here.</p>
            <label>Location
              <select value={note.where} onChange={(e) => { setNote({ ...note, where: e.target.value }); setTrial(""); }}>
                {places(task).map((p) => <option key={p}>{p}</option>)}
              </select>
            </label>
            <label>Criterion
              <select value={note.criterion} onChange={(e) => setNote({ ...note, criterion: e.target.value as Criterion })}>
                {CRITERIA.map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label>Severity
              <select value={note.severity} onChange={(e) => setNote({ ...note, severity: e.target.value as Note["severity"] })}>
                <option>major</option>
                <option>minor</option>
              </select>
            </label>
            <label>Comment
              <textarea value={note.comment} onChange={(e) => setNote({ ...note, comment: e.target.value })} />
            </label>
            <label>Suggested fix
              <input value={note.fix} onChange={(e) => { setNote({ ...note, fix: e.target.value }); setTrial(""); }} />
            </label>
            {canTry && <button onClick={tryFix}>Test formula</button>}
            <button disabled={!note.comment.trim()} onClick={() => { update({ notes: [...draft.notes, note] }); setNote(emptyNote); setTrial(""); }}>
              Add note
            </button>
            {trial && <p role="status">{trial}</p>}
            <ul>
              {draft.notes.map((n, i) => (
                <li key={i}>
                  <strong>{n.where}</strong> ({n.severity} {n.criterion}): {n.comment}{" "}
                  <button onClick={() => update({ notes: draft.notes.filter((_, j) => j !== i) })}>Remove</button>
                </li>
              ))}
            </ul>
          </section>

          <section className="card">
            <h2>Scores and verdict</h2>
            {CRITERIA.map((c) => (
              <div key={c} className="score">
                <label>{c[0]!.toUpperCase() + c.slice(1)} score
                  <select value={draft.scores[c] || ""} onChange={(e) => update({ scores: { ...draft.scores, [c]: Number(e.target.value) } })}>
                    <option value="">-</option>
                    {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                </label>
                <input aria-label={`${c} reason`} placeholder={`Reason for the ${c} score`} value={draft.reasons[c]} onChange={(e) => update({ reasons: { ...draft.reasons, [c]: e.target.value } })} />
              </div>
            ))}
            <label>Verdict
              <select value={draft.verdict} onChange={(e) => update({ verdict: e.target.value as Verdict })}>
                <option value="">-</option>
                {VERDICTS.map((v) => <option key={v}>{v}</option>)}
              </select>
            </label>
            <button className="primary" onClick={submit}>Submit review</button>
            {errors.length > 0 && <ul className="errors" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
            {saved && <p role="status">Saved as record {saved.id}.</p>}
          </section>
        </div>
      </div>

      <section className="card">
        <h2>Feedback records ({records.length})</h2>
        {records.length > 0 && (
          <div className="scroll">
            <table>
              <thead>
                <tr><th>#</th><th>Task</th><th>Verdict</th><th>Accuracy</th><th>Quality</th><th>Usability</th><th>Issues</th></tr>
              </thead>
              <tbody>
                {records.map((r) => (
                  <tr key={r.id}>
                    <td>{r.id}</td><td>{r.task}</td><td>{r.verdict}</td>
                    {CRITERIA.map((c) => <td key={c}>{r.scores[c].score}</td>)}
                    <td>{r.issues.length}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {saved && <pre>{JSON.stringify(saved, null, 2)}</pre>}
        <p><a href="/api/records.jsonl">Download JSONL</a></p>
        <button onClick={async () => { await call("/api/reset", {}); setDrafts({}); setSaved(null); setErrors([]); await refresh(); }}>Reset demo</button>
      </section>
    </main>
  );
}
