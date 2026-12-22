import type { Desk, Run } from "./types";
import { firstName } from "./view";

export default function OnCall({ desk, run }: { desk: Desk; run: Run }) {
  return (
    <>
      <section className="panel">
        <h2>On-call load, last 4 weeks</h2>
        {desk.warnings.map((w) => <p key={w} className="warn">{w}</p>)}
        <div className="scroll">
          <table>
            <thead><tr><th>Engineer</th><th>Night pages (10pm to 7am)</th><th>All pages</th><th>Pages needing no action</th></tr></thead>
            <tbody>
              {desk.load.map((r) => (
                <tr key={r.id}><td>{r.name}</td><td><meter min={0} max={10} value={r.night_pages} /> {r.night_pages}</td><td>{r.pages}</td><td>{r.no_action_pages}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Next four weeks, primary on-call</h3>
        <div className="row">
          {desk.rotation.map((eid, i) => (
            <label key={i}>Week {i + 1} ({desk.week_starts[i]})
              <select aria-label={`Week ${i + 1} primary`} value={eid} onChange={(e) => void run(`/api/rotation/${i + 1}`, "PUT", { engineer: e.target.value })}>
                {desk.engineers.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </label>
          ))}
        </div>
        {desk.warnings.length === 0 && <p className="ok">Rotation has no warnings.</p>}
      </section>
      <section className="panel">
        <h2>Post-incident actions</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Action</th><th>From</th><th>Owner</th><th>Due</th><th></th></tr></thead>
            <tbody>
              {desk.actions.map((a) => (
                <tr key={a.id} className={a.done ? "done" : ""}>
                  <td>{a.title}</td>
                  <td>{a.incident}</td>
                  <td>
                    <select aria-label={`Owner of ${a.title}`} value={a.owner ?? ""} disabled={a.done}
                      onChange={(e) => void run(`/api/actions/${a.id}`, "PATCH", { owner: e.target.value })}>
                      <option value="" disabled>No owner</option>
                      {desk.engineers.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                    </select>
                  </td>
                  <td>{a.due} {a.overdue && <span className="badge overdue">Overdue</span>}</td>
                  <td>{a.done ? "Done" : <button onClick={() => void run(`/api/actions/${a.id}`, "PATCH", { done: true })}>Mark done</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel">
        <h2>Incidents</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Incident</th><th>Service</th><th>Date</th><th>Minutes to restore</th><th>Led by</th></tr></thead>
            <tbody>
              {desk.incidents.map((i) => (
                <tr key={i.id}><td>{i.id}: {i.title}</td><td>{i.service}</td><td>{i.date}</td><td>{i.minutes}</td><td>{firstName(desk.engineers, i.lead)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
