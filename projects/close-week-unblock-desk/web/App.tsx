import { useEffect, useState } from "react";
import type { Blocker, Strategy, Trial } from "../src/types";
import { decide, reset, select, trial, useAppDispatch, useDesk } from "./store";

const money = (cents: number) => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export function App() {
  const state = useDesk((s) => s.state);
  const blockers = useDesk((s) => s.blockers);
  const selected = useDesk((s) => s.selected);
  const error = useDesk((s) => s.error);
  const dispatch = useAppDispatch();
  if (!state) return <main><p>{error || "Loading the close week…"}</p></main>;

  const { plan, queue, decisions } = state;
  const blocker = blockers.find((b) => b.id === selected) ?? blockers[0];

  return (
    <main>
      <header>
        <h1>Close week: {state.daysLeft} working days left. {queue.length === 1 ? "1 engineer is" : `${queue.length} engineers are`} stuck.</h1>
        <p>You run the engineering team behind a bookkeeping product. Unblock the right person first, choose how much of each fix to build, and see what still ships before bookkeepers close the month.</p>
        <div className="stats">
          <div><b>{plan.firmsCovered}</b><span>firms covered before close</span></div>
          <div><b>{plan.firmsAtRisk}</b><span>firms still exposed</span></div>
          <div><b>{plan.debtDays}</b><span>engineer-days owed after close</span></div>
          <button className="ghost" onClick={() => dispatch(reset())}>Reset sample data</button>
        </div>
      </header>

      <section>
        <h2>Who to unblock first</h2>
        <p className="hint">Ranked by firms affected × work waiting behind, per hour of your time. Select a row.</p>
        {queue.length === 0 ? <p>Nobody is waiting on you. Check the close plan below.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>#</th><th>Blocker</th><th>Who is stuck</th><th>Waiting on</th><th>Hours</th><th>Firms</th><th>Days queued behind</th><th>Your time</th></tr></thead>
              <tbody>
                {queue.map(({ blocker: b, daysBehind }, i) => (
                  <tr key={b.id} className={b.id === blocker.id ? "on" : ""}>
                    <td>{i + 1}</td>
                    <td><button className="link" onClick={() => dispatch(select(b.id))}>{b.title}</button></td>
                    <td>{b.engineer}</td><td>{b.waitingOn}</td><td>{b.hoursWaiting}</td><td>{b.firms}</td><td>{daysBehind}</td><td>{b.yourHours} h</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Detail key={blocker.id} blocker={blocker} />

      <section>
        <h2>Close plan</h2>
        <p className="hint">Each fix and the work behind it, against day {plan.daysLeft}.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Work</th><th>Engineer</th><th>Days</th><th>Done on day</th><th>Before close?</th></tr></thead>
            <tbody>
              {plan.lines.map((l) => (
                <tr key={l.task}>
                  <td>{l.task}</td><td>{l.engineer}</td><td>{l.days || "–"}</td><td>{l.finishDay ?? "–"}</td>
                  <td><span className={`tag ${l.ships ? "ok" : l.finishDay === null ? "wait" : "bad"}`}>{l.ships ? "ships" : l.finishDay === null ? "blocked" : "slips"}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Decision log</h2>
        {decisions.length === 0 ? <p className="hint">No decisions yet.</p> : (
          <ul className="log">
            {decisions.map((d) => {
              const b = blockers.find((x) => x.id === d.blockerId);
              return (
                <li key={d.blockerId}>
                  <b>{b?.title}</b>: {b?.options.find((o) => o.id === d.optionId)?.name}
                  <div>Why: {d.reason}</div>
                  {d.evidence && <div className="hint">{d.evidence}</div>}
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </main>
  );
}

function Detail({ blocker }: { blocker: Blocker }) {
  const state = useDesk((s) => s.state)!;
  const error = useDesk((s) => s.error);
  const dispatch = useAppDispatch();
  const made = state.decisions.find((d) => d.blockerId === blocker.id);
  const [optionId, setOption] = useState("");
  const [reason, setReason] = useState("");
  useEffect(() => {
    if (!made) {
      setOption("");
      setReason("");
    }
  }, [made]);

  return (
    <section className="detail">
      <h2>{blocker.title}</h2>
      <p>{blocker.story}</p>
      <p><b>{blocker.engineer} asks:</b> {blocker.ask}</p>
      {blocker.id === "double-post" && <RetryTest />}
      <h3>Ship options</h3>
      <div className="options">
        {blocker.options.map((o) => (
          <label key={o.id} className={`option ${(made?.optionId ?? optionId) === o.id ? "on" : ""}`}>
            <input type="radio" name="option" checked={(made?.optionId ?? optionId) === o.id} disabled={!!made} onChange={() => setOption(o.id)} />
            <span>
              <b>{o.name}</b>
              <span className="meta">{o.days} engineer-{o.days === 1 ? "day" : "days"} · <span className={`tag ${o.risk === "low" ? "ok" : o.risk === "medium" ? "wait" : "bad"}`}>{o.risk} risk</span> · {o.debtDays} {o.debtDays === 1 ? "day" : "days"} owed later</span>
              <span className="hint">{o.riskNote}</span>
            </span>
          </label>
        ))}
      </div>
      {made ? <p className="done">Decided. {blocker.engineer} is unblocked. See the close plan below.</p> : (
        <form onSubmit={(e) => { e.preventDefault(); dispatch(decide({ blockerId: blocker.id, optionId, reason })); }}>
          <label>Why this one? (the team reads it later)
            <textarea rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <button type="submit">Decide and unblock</button>
        </form>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}

const TESTS: { strategy: Strategy; label: string }[] = [
  { strategy: "cleanup", label: "Test: no guard (cleanup later)" },
  { strategy: "check-first", label: "Test: look before saving" },
  { strategy: "unique-key", label: "Test: unique key" },
];

function RetryTest() {
  const trials = useDesk((s) => s.trials);
  const testing = useDesk((s) => s.testing);
  const dispatch = useAppDispatch();
  const results = TESTS.map((t) => trials[t.strategy]).filter((t): t is Trial => !!t);
  return (
    <div className="test">
      <h3>Reproduce it: the provider sends 12 transactions twice at once</h3>
      <div className="row">
        {TESTS.map((t) => (
          <button key={t.strategy} className="ghost" disabled={!!testing} onClick={() => dispatch(trial(t.strategy))}>
            {testing === t.strategy ? "Running…" : t.label}
          </button>
        ))}
      </div>
      {results.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Guard tested</th><th>Delivered</th><th>Saved</th><th>Duplicates</th><th>Cash overstated by</th></tr></thead>
            <tbody>
              {results.map((r) => (
                <tr key={r.strategy}>
                  <td>{TESTS.find((t) => t.strategy === r.strategy)!.label.replace("Test: ", "")}</td>
                  <td>{r.delivered}</td><td>{r.stored}</td>
                  <td><span className={`tag ${r.duplicates ? "bad" : "ok"}`}>{r.duplicates}</span></td>
                  <td>{money(r.overstatedCents)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
