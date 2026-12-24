import { useState } from "react";
import type { Queue, Settings, TrainingRequest } from "./types";
import { DECISION, num, pct, place } from "./view";

const FIELDS: [keyof Settings, string][] = [
  ["capacity_hours", "Design hours you have"], ["practice_hours", "Hours for a practice session"], ["job_aid_hours", "Hours for a job aid"]];

export function Week({ work, queue, onOpen, onSettings }: {
  work: { requests: TrainingRequest[]; settings: Settings }; queue: Queue; onOpen: (id: string) => void;
  onSettings: (s: Settings) => Promise<void>;
}) {
  const [draft, setDraft] = useState(work.settings);
  const [error, setError] = useState("");
  const waits = queue.items.filter((i) => i.fits === false);
  const open = queue.assessments.filter((a) => a.decision === "not_ready").length;
  const title = (id: string) => work.requests.find((r) => r.id === id)!.title;
  const set = (key: keyof Settings, value: number) => {
    const next = { ...draft, [key]: value };
    setDraft(next);
    onSettings(next).then(() => setError(""), (e: Error) => setError(e.message));
  };
  return (
    <section>
      <h1>Sponsors asked for {num(queue.asked)} hours of course design. The evidence backs {num(queue.backed)}.</h1>
      <p className="lead">Before anyone drafts a course: would it close the gap, or is something else in the way?
        {open > 0 && ` ${open} of ${queue.assessments.length} requests cannot be answered yet, and the desk says what to go and find out.`}</p>
      <div className="figures">
        {FIELDS.map(([key, label]) => (
          <label key={key}>{label}
            <input type="number" min={key === "capacity_hours" ? 0 : 1} value={draft[key]} onChange={(e) => set(key, Number(e.target.value))} />
          </label>))}
        <p><b>{num(queue.held)} h</b> on hold until something else is fixed</p>
        <p><b>{num(queue.seat_hours_saved)} h</b> of staff time kept out of courses nobody needs</p>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {waits.map((i) => <p className="note" key={i.id}><b>{title(i.id)}</b> is backed but waits. It needs {num(i.hours)} hours
        and {num(queue.left)} of your {num(queue.capacity)} are left.</p>)}
      <div className="scroll">
        <table className="requests">
          <thead><tr><th>What the sponsor asked for</th><th>Today / target</th><th>What the evidence says</th><th className="n">Hours asked</th><th className="n">Hours backed</th><th /></tr></thead>
          <tbody>
            {queue.assessments.map((a) => {
              const r = work.requests.find((x) => x.id === a.id)!, d = DECISION[a.decision];
              return (
                <tr key={a.id}>
                  <td><b>{a.title}</b>{r.must_do && <span className="must">Safety or legal</span>}<q>{r.ask}</q><small>{r.sponsor}</small></td>
                  <td className="nowrap"><b>{pct(a.rate)}</b> / {pct(a.target)}<small>{r.metric}</small></td>
                  <td><span className={`tag ${d.tone}`}>{d.tag}</span><b>{a.headline}</b><small>{a.reason}</small></td>
                  <td className="n">{num(a.asked_hours)}</td>
                  <td className="n"><b>{place(queue, a.id)}</b></td>
                  <td><button onClick={() => onOpen(a.id)} aria-label={`Open ${a.title}`}>Open</button></td>
                </tr>);
            })}
          </tbody>
        </table>
      </div>
      {!queue.assessments.length && <p>No requests. Add one, or reset the sample data.</p>}
      <button className="quiet" onClick={() => onOpen("new")} disabled={queue.assessments.length >= 20}>Add a request</button>
      <p className="muted">Safety and legal work takes hours first. After that, the work that returns the most per design hour.</p>
    </section>
  );
}
