import { useCallback, useEffect, useState } from "react";
import { call, Refused, type Role } from "./api";
import { CertifyForm } from "./CertifyForm";
import { EvidencePanel } from "./EvidencePanel";
import { ExtractPanel } from "./ExtractPanel";
import { Flow } from "./Flow";
import { RowsPanel } from "./RowsPanel";
import type { SliceState } from "./types";
import { currentStep, money, next, steps, verdict, type Press } from "./view";

export type Act = (method: string, path: string, body: unknown, as: { role: Role; campus?: string } | undefined, done: string) => Promise<boolean>;

export function App() {
  const [state, setState] = useState<SliceState | null>(null);
  const [said, setSaid] = useState<{ text: string; bad: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [formKey, setFormKey] = useState(0);

  const refresh = useCallback(async () => {
    try {
      setState(await call<SliceState>("GET", "/api/state"));
    } catch (e) {
      setSaid({ text: (e as Error).message, bad: true });
    }
  }, []);

  useEffect(() => {
    void refresh();
    const onFocus = () => document.visibilityState === "visible" && void refresh();
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [refresh]);

  useEffect(() => {
    if (!said || said.bad) return;
    const timer = setTimeout(() => setSaid(null), 6000);
    return () => clearTimeout(timer);
  }, [said]);

  const act: Act = async (method, path, body, as, done) => {
    setBusy(true);
    try {
      setState(await call<SliceState>(method, path, body, as));
      setSaid({ text: done, bad: false });
      return true;
    } catch (e) {
      setSaid({ text: (e as Error).message, bad: true });
      if (e instanceof Refused && e.status === 409) await refresh();
      return false;
    } finally {
      setBusy(false);
    }
  };

  if (!state)
    return (
      <main className="page">
        <h1>Can enrollment certification leave the old system today?</h1>
        <p>{said ? said.text : "Reading both databases."}</p>
        {said && <button onClick={() => void refresh()}>Try again</button>}
      </main>
    );

  const v = verdict(state);
  const step = currentStep(state);
  const onNew = state.owner === "new";
  const lead = { role: "release-lead" as const };
  const { payment } = state;
  const go = next(state);
  const leaves = state.rows.find((r) => r.state === "in-step" && r.new.status === "C" && r.new.amount > 0);

  const press: Record<Exclude<Press, null>, { label: string; run: () => Promise<boolean> }> = {
    match: { label: "Match the old rule", run: () => act("POST", "/api/rule/match-old", undefined, lead, "The new service now cuts decimals like the old one. The requests were compared again.") },
    "to-new": { label: "Switch writes to the new service", run: () => act("POST", "/api/switch", { to: "new", epoch: state.epoch }, lead, "The new service owns the writes. DB2 gets a copy of each one.") },
    withdraw: {
      label: "Save a withdrawal, stop the relay",
      run: async () => !!leaves && act("PUT", `/api/certifications/${leaves.studentId}`, { credits: 0, status: "W", note: "", version: leaves.new.version, failAt: "before-send" }, { role: "campus-officer", campus: leaves.campus },
        `${leaves.studentId} is withdrawn in the new service. The relay stopped before it told DB2.`),
    },
    "to-old": { label: "Switch back to the old system", run: () => act("POST", "/api/switch", { to: "old", epoch: state.epoch }, lead, "Writes go to the old system again. Nothing was lost.") },
    restart: { label: "Restart the relay", run: () => act("POST", "/api/relay/restart", undefined, lead, "The relay is running and has delivered what was waiting.") },
    replay: { label: "Replay the full term", run: () => act("POST", "/api/replay", { traffic: "full-term" }, lead, "Replayed. Nothing was saved in either database.") },
  };
  const other = onNew ? "to-old" : "to-new";

  return (
    <main className="page">
      <header className="top">
        <p className="slice">
          <strong>Aid slice cutover desk</strong> For the team that replaces a live student aid system piece by piece, DB2 to SQL Server. For one piece, the desk decides whether its writes may move, and whether you can still go back.
        </p>
        <button className="quiet" disabled={busy} onClick={async () => {
          if (await act("POST", "/api/reset", undefined, undefined, "The sample data is back as it was.")) setFormKey((k) => k + 1);
        }}>
          Reset sample data
        </button>
      </header>

      <section className="verdict">
        <p className="which">This piece: enrollment certification for a state tuition grant, <code>PUT /api/certifications</code></p>
        <h1>{onNew ? "Enrollment certification runs on the new service. Can we still go back?" : "Can enrollment certification leave the old system today?"}</h1>
        <div className="call">
          <p className={v.good ? "stamp good" : "stamp bad"}>{v.stamp}</p>
          <p className="reason">{v.text}</p>
        </div>
        <div className="next">
          <p>{go.step && <strong>Step {go.step} of {steps.length}. </strong>}{go.text}</p>
          {go.press && <button disabled={busy} onClick={press[go.press].run}>{press[go.press].label}</button>}
          {go.press !== other && <button className="warn" disabled={busy} onClick={press[other].run}>{press[other].label}</button>}
        </div>
        <ul className="checks">
          {state.gate.checks.map((c) => (
            <li key={c.id} className={c.pass ? "pass" : "fail"}>
              <span className="mark">{c.pass ? "Pass" : "Fail"}</span>
              <span><strong>{c.label}</strong> {c.detail}</span>
            </li>
          ))}
        </ul>
        <p className={payment.wrongBy > 0 ? "payment wrong" : "payment"}>
          {payment.wrongBy > 0 ? (
            <>The payment run still reads DB2. Started now, it would pay <b>{money(payment.wouldPay)}</b> where <b>{money(payment.shouldPay)}</b> is certified: {payment.wrongRows === 1 ? "one award is" : `${payment.wrongRows} awards are`} wrong, by <b>{money(payment.wrongBy)}</b>.</>
          ) : (
            <>The payment run still reads DB2. Started now, it would pay <b>{money(payment.wouldPay)}</b>, exactly what is certified.</>
          )}
        </p>
      </section>

      <section aria-label="Guided path" className="guide">
        <ol>
          {steps.map((name, i) => (
            <li key={name} className={i < step ? "done" : i === step ? "now" : ""} aria-current={i === step ? "step" : undefined}>{name}</li>
          ))}
        </ol>
        {(state.epoch > 1 || step > 0) && <p>All visitors share this sample. If you did not get it to this point yourself, press Reset sample data to start at step 1.</p>}
      </section>

      <Flow state={state} busy={busy} act={act} />

      <div className="work">
        {!onNew && <EvidencePanel state={state} busy={busy} act={act} />}
        <CertifyForm key={formKey} state={state} busy={busy} act={act} />
        <section className={onNew ? "journal" : "journal wide"}>
          <h2>What happened</h2>
          <ol reversed>
            {state.journal.slice(0, 14).map((j) => (
              <li key={j.seq} className={j.kind}>
                <time dateTime={j.at}>{new Date(j.at).toLocaleTimeString("en-US", { hour12: false })}</time> {j.text}
              </li>
            ))}
          </ol>
        </section>
      </div>

      <RowsPanel state={state} busy={busy} act={act} />
      <ExtractPanel />

      <footer>All students, colleges and amounts are invented. Two separate database files stand in for DB2 and SQL Server. The desk signs you in for the role each button needs. Every visitor works on the same sample, and it starts over after 30 minutes without a press.</footer>

      <div className="said" role="status">
        {said && (
          <p className={said.bad ? "bad" : ""}>
            <span>{said.text}</span>
            <button className="quiet" onClick={() => setSaid(null)}>Close</button>
          </p>
        )}
      </div>
    </main>
  );
}
