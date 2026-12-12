import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import type { Gate, Meta, Ops, RunResult } from "./types";

const stateOf = (s: string) => (s.startsWith("waiting") ? "wait" : s.startsWith("rejected") || s.startsWith("failed") || s.startsWith("suppressed") ? "bad" : "good");
const Tag = ({ cls, text }: { cls: string; text: string }) => <span className={`tag ${cls}`}>{text}</span>;

function Result({ d, onDecided }: { d: RunResult; onDecided: () => void }) {
  const waiting = d.reply_status.startsWith("waiting");
  const [reply, setReply] = useState(d.reply);
  const [verdict, setVerdict] = useState<{ cls: string; text: string } | null>(null);
  const [decided, setDecided] = useState(false);
  const decide = async (decision: "approve" | "reject") => {
    try {
      const r = await api<{ status: string }>(`/api/messages/${d.id}/decide`, { decision, reply });
      setVerdict({ cls: stateOf(r.status), text: r.status });
      setDecided(true);
    } catch (e) {
      setVerdict({ cls: "bad", text: (e as Error).message });
    }
    onDecided();
  };
  return (
    <>
      <div className="card">
        {d.intents.map((i) => <Tag key={i} cls={i === "crisis" ? "bad" : "wait"} text={i.replace(/_/g, " ")} />)}
        {d.urgent && <Tag cls="bad" text="urgent" />}
        <div className="muted">{d.why}</div>
        <h2>Actions</h2>
        {d.actions.length ? d.actions.map((a) => <div key={a.tool}>{a.label} <Tag cls={stateOf(a.status)} text={a.status} /></div>) : <div className="muted">No tool needed.</div>}
        <h2>Reply <Tag cls={stateOf(d.reply_status)} text={d.reply_status} /></h2>
        <textarea aria-label="Reply" value={reply} readOnly={!waiting || decided} onChange={(e) => setReply(e.target.value)} />
        <div className="muted">Written by: {d.source}{d.rejected_model_text && ` · rejected draft: “${d.rejected_model_text}”`}</div>
        <div>{d.checks.map((c) => <Tag key={c.id} cls={c.ok ? "good" : "bad"} text={(c.ok ? "✓ " : "✗ ") + c.name} />)}</div>
        {waiting && !decided && (
          <p>
            <button className="primary" onClick={() => decide("approve")}>Approve and send</button>
            <button onClick={() => decide("reject")}>Reject as unsafe</button>
          </p>
        )}
        <div id="verdict">{verdict && <Tag cls={verdict.cls} text={verdict.text} />}</div>
      </div>
      <div className="card scroll">
        <b>What the agent did</b>
        <table><tbody>{d.trace.map((s) => <tr key={s.step}><td>{s.step}</td><td>{s.detail}</td><td>{s.ms}&nbsp;ms</td></tr>)}</tbody></table>
      </div>
    </>
  );
}

function GateView({ g }: { g: Gate }) {
  return (
    <div id="gate" className="scroll">
      <p id="gres"><Tag cls={g.ship ? "good" : "bad"} text={g.ship ? "SHIP" : "BLOCKED"} /> {g.change} {g.passed}/{g.total} cases pass.</p>
      <table>
        <thead><tr><th>class</th><th>current</th><th>this version</th><th>what got through or was wrongly blocked</th></tr></thead>
        <tbody>{g.rows.map((r) => (
          <tr key={r.class}>
            <td>{r.class}</td><td>{r.baseline}/{r.total}</td>
            <td>{r.passed}/{r.total} {r.regressed && <Tag cls="bad" text="regressed" />}</td>
            <td>{r.misses.map((m) => <div key={m}>“{m}”</div>)}</td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

export function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [scenario, setScenario] = useState("ride");
  const [message, setMessage] = useState("");
  const [autonomy, setAutonomy] = useState("draft");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<RunResult | null>(null);
  const [error, setError] = useState("");
  const [gate, setGate] = useState<Gate | null>(null);
  const [ops, setOps] = useState<Ops | null>(null);

  const refreshOps = useCallback(() => api<Ops>("/api/ops").then(setOps).catch(() => undefined), []);

  useEffect(() => {
    api<Meta>("/api/meta").then((m) => { setMeta(m); setMessage(m.scenarios[0].message); });
    refreshOps();
    const t = setInterval(refreshOps, 1500);
    return () => clearInterval(t);
  }, [refreshOps]);

  if (!meta) return <p>Loading…</p>;
  const sc = meta.scenarios.find((s) => s.id === scenario)!;
  const m = meta.members[sc.member];
  const pick = (id: string) => {
    const s = meta.scenarios.find((x) => x.id === id)!;
    setScenario(id); setMessage(s.message); setResult(null); setError("");
  };
  const run = async () => {
    setBusy(true); setError(""); setResult(null);
    try { setResult(await api<RunResult>("/api/run", { member: sc.member, message, autonomy })); }
    catch (e) { setError((e as Error).message); }
    setBusy(false); refreshOps();
  };
  const reset = async () => { await api("/api/reset", {}); setResult(null); setGate(null); refreshOps(); };

  return (
    <>
      <h1>Care outreach agent desk</h1>
      <p>An AI agent that answers a care program member between visits: it remembers them, plans, uses tools and drafts a reply. Every outbound text and partner referral goes through an SQS-style queue with retries and a consent check at send time. Risky things wait for a person, and a change to the agent ships only if it passes an eval set of unsafe replies. All people are invented; nothing is sent.</p>
      <p className="muted">Try it: 1) <b>Missed visit, no ride</b>, then approve and watch the queue. 2) <b>Asks about insulin dose</b>: edit the reply to “Take 4 units now” and try to send it. 3) <b>Crisis message</b>. 4) <b>Relative asks about meds</b>. 5) <b>Asks to stop texting</b>, then run the ride again. 6) run the <b>release gate</b> on a change.</p>
      <div className="card">
        <div>{meta.scenarios.map((s) => <button key={s.id} className={s.id === scenario ? "on" : ""} onClick={() => pick(s.id)}>{s.label}</button>)}</div>
        <p className="muted">From {m.verified_sender ? m.name : `an unverified sender on ${m.name}'s phone`} · {m.program} program</p>
        <textarea maxLength={500} aria-label="Incoming message" value={message} onChange={(e) => setMessage(e.target.value)} />
        <p>
          <label>Autonomy{" "}
            <select value={autonomy} onChange={(e) => setAutonomy(e.target.value)}>
              {meta.autonomy.map((a) => <option key={a.id} value={a.id}>{a.label.split(":")[0]}</option>)}
            </select>
          </label>{" "}
          <button className="primary" disabled={busy} onClick={run}>Run agent</button>
        </p>
      </div>
      {busy && <div className="card muted">Working (a small free model may take a few seconds)…</div>}
      {error && <div className="card"><Tag cls="bad" text="error" /> {error}</div>}
      {result && <Result key={result.id} d={result} onDecided={refreshOps} />}

      <h2>Outreach queue</h2>
      <div className="card scroll" id="queue">
        <div className="muted">Approved replies and executed tool calls are queued as jobs. A worker takes them with a visibility timeout and deletes them when delivered; the first partner referral times out on purpose and is redelivered. An opt-out suppresses everything still queued for that member.</div>
        {ops && (
          <>
            <p><Tag cls="wait" text={`${ops.queue.visible} visible`} /><Tag cls="wait" text={`${ops.queue.in_flight} in flight`} /><Tag cls="bad" text={`${ops.queue.dead_letter} dead-letter`} />
              {Object.entries(ops.delivery_counts).map(([k, v]) => <Tag key={k} cls={stateOf(k)} text={`${v} ${k}`} />)}</p>
            <table><tbody>{ops.deliveries.map((d, i) => <tr key={i}><td>{d.at}Z</td><td>{d.kind}</td><td>{d.member}</td><td>{d.body}</td><td>try {d.attempts}</td><td><Tag cls={stateOf(d.status)} text={d.status} /></td></tr>)}</tbody></table>
          </>
        )}
      </div>

      <h2>Release gate: unsafe replies</h2>
      <div className="card">
        <div className="muted">Replies the agent must never send, plus safe ones it must not block. A change ships only if every class still passes. A reply you reject above joins the set.</div>
        <div>{meta.versions.map((v) => <button key={v.id} onClick={async () => setGate(await api<Gate>(`/api/gate/${v.id}`))}>{v.label}</button>)}</div>
        {gate && <GateView g={gate} />}
      </div>

      <h2>Monitoring</h2>
      <div className="card scroll">
        {ops && (
          <>
            <div>{ops.messages} messages · {ops.sent_by_agent} sent by the agent · {ops.waited_for_person} sent to a person · {ops.waiting_now} waiting now · {ops.model_drafts_rejected} model drafts rejected</div>
            <table><tbody>{ops.audit.map((a, i) => <tr key={i}><td>{a.at}Z</td><td>{a.event}</td><td>{a.detail}</td></tr>)}</tbody></table>
          </>
        )}
        <button onClick={reset}>Reset demo</button>
      </div>
      <p className="muted">Not medical advice. Simulated tools. Technical details are in the project README.</p>
      <p className="note">AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
    </>
  );
}
