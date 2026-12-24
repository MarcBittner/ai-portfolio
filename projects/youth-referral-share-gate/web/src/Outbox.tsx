import type { State } from "./api";
import { SENT, time } from "./view";

export function Outbox({ state, busy, act }: { state: State; busy: boolean; act: (path: string, body: object) => void }) {
  const next = state.outbox.map((r) => r.due).filter((d): d is string => !!d).sort()[0];
  return (
    <section className="panel" id="outbox"><h2>3. Outbox</h2>
      <div className="row">
        <span>Sample clock: <strong>{time(state.now)}</strong></span>
        <button className={next ? "main" : ""} disabled={busy || !next} onClick={() => act("pass-time", {})}>{next ? `Let time pass to ${time(next)}` : "Nothing is waiting"}</button>
        <label>The partner's system<select value={state.partnerMode} disabled={busy} onChange={(e) => act("partner-mode", { mode: e.target.value })}>
          <option value="lost">gets it, but the next answer is lost</option><option value="works">works</option><option value="down">does not answer</option></select></label>
      </div>
      {state.outbox.length === 0 ? <p className="note">Nothing has been sent. The consent is checked again before each try.</p> : (
        <div className="two">
          <div><h3>Our side</h3>{[...state.outbox].reverse().map((r) => (
            <article key={r.id} className={`card out-${r.status}`}>
              <h3>{r.title} <span className="status">{SENT[r.status]}</span></h3>
              {r.kind !== "alert" && <p>{Object.entries(r.payload).map(([k, v]) => k === "body" ? v : `${state.labels[k]}: ${v}`).join(" · ")}</p>}
              <ol>{r.history.map((h, i) => <li key={i}><time>{time(h.at)}</time> {h.text}</li>)}</ol>
              {(r.status === "recall" || r.status === "call") && <button disabled={busy} onClick={() => act("close", { id: r.id })}>{r.status === "recall" ? "They deleted it" : "Settled by phone"}</button>}
              <small>Key {r.key}</small>
            </article>))}</div>
          <div><h3>The partner's side</h3><p className="note">We cannot see this in real life. The demo shows it.</p>
            {state.inbox.length === 0 ? <p>Nothing has arrived.</p> : state.inbox.map((r) => (
              <article key={r.partner + r.key} className="card"><h3>{state.partners.find((p) => p.id === r.partner)?.name}: 1 referral</h3>
                <p>{Object.entries(r.payload).map(([k, v]) => `${state.labels[k]}: ${v}`).join(" · ")}</p>
                <small>Key {r.key}, arrived {r.deliveries === 1 ? "once" : `${r.deliveries} times and counted once`}</small></article>))}</div>
        </div>)}
    </section>
  );
}
