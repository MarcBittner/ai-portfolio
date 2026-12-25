import { useState } from "react";
import { call } from "./api";
import type { Act } from "./App";
import type { Customer, Letter, Note, Question, Work } from "./types";
import { STATE } from "./view";

type Props = { c: Customer; busy: boolean; act: Act };

function Item({ q, c, busy, act, work }: Props & { q: Question; work?: Work }) {
  const s = STATE[q.state];
  const blocked = ["untrue", "out_of_date", "no_answer"].includes(q.state);
  return (
    <li className={`question ${s.tone}`}>
      <div className="row between">
        <h3>{q.question}</h3>
        <span className={`badge ${s.tone}`}>{s.label}</span>
      </div>
      {q.answer && <p className={q.state === "untrue" || q.state === "recall" ? "struck" : ""}>{q.answer}</p>}
      {q.false_claims.map((f) => (
        <p className="truth" key={f.draft}><strong>For {c.model}:</strong> {f.truth}</p>
      ))}
      {q.state === "out_of_date" && <p className="truth">The evidence is from {q.approved}. The limit is 12 months.</p>}
      {work && <p>{work.team} is writing the answer. Done {work.finish}, needed by {work.needed}{work.late ? ". Too late." : "."}</p>}
      {q.promise.broken && <p className="promise"><strong>Sales promise.</strong> {q.promise.text} Your reply will say so.</p>}
      {blocked && (
        <button className="quiet" disabled={busy} onClick={() => act(`/api/customers/${c.id}/fix?topic=${q.topic}`)}>
          {q.replacement ? "Use the approved answer that fits" : `Ask ${q.team}`}
        </button>
      )}
    </li>
  );
}

export function Questions({ c, busy, act, queue }: Props & { queue: Work[] }) {
  return (
    <section className="panel">
      <div className="row between">
        <h2>Their {c.total} questions</h2>
        <button className="quiet" disabled={busy} onClick={() => act(`/api/customers/${c.id}/send`)}>Send answers</button>
      </div>
      <ul>
        {c.questions.map((q) => (
          <Item key={q.topic} q={q} c={c} busy={busy} act={act} work={queue.find((w) => w.id === q.request_id)} />
        ))}
      </ul>
    </section>
  );
}

export function Deployments({ c, busy, act }: Props) {
  return (
    <section className="panel">
      <h2>Which deployment meets their rules</h2>
      {c.rules.map((r) => (
        <label key={r.id} className="rule">
          <input type="checkbox" checked={r.on} disabled={busy}
            onChange={(e) => act(`/api/customers/${c.id}/rule`, { rule: r.id, on: e.target.checked })} />
          <span>{r.text} <span className="muted">({r.by})</span></span>
        </label>
      ))}
      <div className="scroll">
        <table className="stack">
          <thead><tr><th>Deployment</th><th>Weeks to go live</th><th>Result</th><th><span className="hidden">Change</span></th></tr></thead>
          <tbody>
            {c.fit.map((f) => (
              <tr key={f.model}>
                <td data-label="Deployment">{f.name}</td>
                <td data-label="Weeks to go live">{f.weeks}</td>
                <td data-label="Result">{f.fails.length ? f.fails.map((x) => <div key={x.rule} className="no">Breaks their rule "{x.rule}". Our answer would be "{x.because}"</div>) : <span className="yes">Meets every rule</span>}</td>
                <td>{f.model === c.model_id ? "Current" : (
                  <button className="quiet" disabled={busy} aria-label={`Move to ${f.name}`}
                    onClick={() => act(`/api/customers/${c.id}/move`, { model: f.model })}>Move</button>
                )}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Queue({ queue, current, busy, act }: { queue: Work[]; current: string; busy: boolean; act: Act }) {
  return (
    <section className="panel" id="teams">
      <h2>Waiting on other teams</h2>
      <p className="muted">All customers. A team works on one request at a time, and writes an answer once for all customers it is true for. An answer must be done two working days before the review.</p>
      {queue.length === 0 ? <p>No open request.</p> : (
        <div className="scroll">
          <table className="stack">
            <thead><tr><th>Team</th><th>Answer</th><th>Done</th><th>Needed</th><th><span className="hidden">Speed up</span></th></tr></thead>
            <tbody>
              {queue.map((w) => (
                <tr key={w.id} className={w.customer_id === current ? "current" : ""}>
                  <td data-label="Team">{w.team}</td>
                  <td data-label="Answer">{w.name}<div className="muted">{w.customer}, {w.model}</div></td>
                  <td data-label="Done" className={w.late ? "no" : ""}>{w.finish}{w.late && <div>Late</div>}{w.escalated && <div>Escalated</div>}</td>
                  <td data-label="Needed">{w.needed}</td>
                  <td>{w.late && !w.escalated && (
                    <div className="row">
                      <button className="quiet" disabled={busy} onClick={() => act(`/api/requests/${w.id}/first`)}>Put first</button>
                      <button disabled={busy} onClick={() => act(`/api/requests/${w.id}/escalate`)}>Escalate</button>
                    </div>
                  )}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function LetterView({ l }: { l: Letter }) {
  return (
    <details open className="letter">
      <summary><strong>{l.kind}</strong>, {l.day}, written for {l.model}</summary>
      {l.promises.map((p) => <p key={p} className="promise">{p}</p>)}
      {l.withdrawn.map((w) => <p key={w.topic}><strong>Withdrawn: {w.topic}.</strong> Please do not rely on: <span className="struck">{w.answer}</span></p>)}
      {l.answers.map((a) => <p key={a.topic}><strong>{a.topic}.</strong> {a.answer}</p>)}
      {l.follow.length > 0 && <p><strong>To follow:</strong> {l.follow.map((f) => `${f.topic} on ${f.date}`).join(", ")}.</p>}
    </details>
  );
}

const WRITING = "Writing. This can take up to 20 seconds.";
const AUDIENCES = ["CISO", "Architecture review board", "CIO"];

export function Letters({ c }: { c: Customer }) {
  const [audience, setAudience] = useState(AUDIENCES[0]);
  const [note, setNote] = useState<Note | null>(null);
  const [state, setState] = useState("");

  async function write() {
    setState(WRITING);
    setNote(null);
    try {
      setNote(await call<Note>(`/api/customers/${c.id}/note`, "POST", { audience }));
      setState("");
    } catch (e) {
      setState((e as Error).message);
    }
  }

  return (
    <section className="panel" id="received">
      <h2>What {c.name} has received</h2>
      {c.letters.length === 0 ? <p>Nothing yet.</p> : (
        <>
          <div className="row">
            <label>Cover note for <select value={audience} onChange={(e) => { setAudience(e.target.value); setNote(null); }}>
              {AUDIENCES.map((a) => <option key={a}>{a}</option>)}
            </select></label>
            <button disabled={state === WRITING} onClick={write}>Write cover note</button>
          </div>
          {state && <p role="status">{state}</p>}
          {note && (
            <div className="note">
              <p className="muted"><strong>{note.source === "model" ? `Written by a model (${note.label})` : "Standard text, not written by a model"}.</strong> {note.reason}</p>
              <p className="pre">{note.text}</p>
            </div>
          )}
          {c.letters.map((l, i) => <LetterView key={c.letters.length - i} l={l} />)}
        </>
      )}
    </section>
  );
}
