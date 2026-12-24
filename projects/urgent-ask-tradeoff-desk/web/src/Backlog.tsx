import { useState } from "react";
import { call } from "./api";
import type { Imported, Item, Plan } from "./types";
import { mondayOf, removeItem } from "./view";

export function Backlog({ plan, edit, toDecide }: { plan: Plan; edit: (p: Plan) => void; toDecide: () => void }) {
  const [text, setText] = useState("");
  const [report, setReport] = useState<Imported | null>(null);
  const [problem, setProblem] = useState("");

  const example = async () => {
    try {
      setText((await call<{ csv: string }>("import/example")).csv);
      setProblem("");
    } catch (e) {
      setProblem((e as Error).message);
    }
  };
  const load = async () => {
    try {
      const got = await call<Imported>("import", { plan, csv: text });
      edit(got.plan);
      setReport(got);
      setProblem("");
    } catch (e) {
      setReport(null);
      setProblem((e as Error).message);
    }
  };
  const change = (id: string, by: Partial<Item>) => edit({ ...plan, items: plan.items.map((i) => (i.id === id ? { ...i, ...by } : i)) });

  return (
    <>
      <section className="panel">
        <h2>Bring your own Azure Boards export</h2>
        <p>Export a query as CSV with these columns: ID, Work Item Type, Title, State, Area Path, Remaining Work, Parent, Target Date, Tags, and Assigned To and Priority if you use them.
          Features with a date become commitments. Their open tasks become the work, and the Area Path gives the discipline.</p>
        <p className="hint">Tag a feature <code>fixed-date</code> when its date is set from outside. Tag a task <code>after-1234</code> when it waits for item 1234.
          It replaces the work here and keeps the team. The text is read and forgotten by the server.</p>
        <label className="wide">CSV text
          <textarea rows={9} value={text} maxLength={300000} spellCheck={false} onChange={(e) => setText(e.target.value)} />
        </label>
        <div className="row">
          <button disabled={!text.trim()} onClick={load}>Read this backlog</button>
          <button className="quiet" onClick={example}>Fill in an example</button>
          <label className="file">Or choose a file <input type="file" accept=".csv,text/csv" onChange={async (e) => {
            const f = e.target.files?.[0];
            if (f && f.size > 300000) setProblem("That file is larger than 300 KB. Export fewer items.");
            else if (f) {
              setText(await f.text());
              setProblem("");
            }
          }} /></label>
        </div>
        {problem && <p role="alert">{problem}</p>}
        {report && (
          <div role="status">
            <p className="good">{report.plan.items.length} commitments with {report.plan.items.reduce((n, i) => n + i.tasks.length, 0)} open
              tasks loaded. Finished items left out: {report.finished}. <button className="small" onClick={toDecide}>See if the dates hold</button></p>
            {report.skipped.length > 0 && <><h3>Rows that were not used</h3>
              <ul>{report.skipped.map((s) => <li key={s.row}>Row {s.row}, {s.title}: {s.reason}</li>)}</ul></>}
            {report.notes.length > 0 && <ul>{report.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
          </div>
        )}
      </section>

      <section className="panel">
        <h2>Commitments in the plan</h2>
        <label className="inline">Plan starts on the Monday of <input type="date" value={plan.start}
          onChange={(e) => e.target.value && edit({ ...plan, start: mondayOf(e.target.value) })} /></label>
        <div className="scroll">
          <table className="cards commitments">
            <thead><tr><th>ID</th><th>Commitment</th><th>Open work</th><th>Promised</th><th>Fixed</th><th /></tr></thead>
            <tbody>
              {plan.items.filter((i) => i.state !== "asked").map((i) => (
                <tr key={i.id} className={i.state}>
                  <td className="id">{i.id}</td><td className="title">{i.title}</td>
                  <td data-label="Open work" className="work">{i.tasks.map((t) => `${t.discipline} ${t.hours} h`).join(", ")}</td>
                  <td data-label="Promised"><input type="date" aria-label={`Promised date, ${i.title}`} value={i.due} onChange={(e) => e.target.value && change(i.id, { due: e.target.value })} /></td>
                  <td data-label="Fixed"><input type="checkbox" aria-label={`Fixed date, ${i.title}`} checked={i.fixed} onChange={(e) => change(i.id, { fixed: e.target.checked })} /></td>
                  <td className="nowrap acts">
                    <button className="quiet small" onClick={() => change(i.id, { state: i.state === "paused" ? "committed" : "paused" })}>{i.state === "paused" ? "Resume" : "Pause"}</button>{" "}
                    <button className="quiet small" aria-label={`Remove ${i.title}`} onClick={() => edit(removeItem(plan, i.id))}>Remove</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
