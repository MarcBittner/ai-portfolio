import { useCallback, useEffect, useState } from "react";
import { call, Refused, type Role } from "./api";
import { CertifyForm } from "./CertifyForm";
import { EvidencePanel } from "./EvidencePanel";
import { ExtractPanel } from "./ExtractPanel";
import { Flow } from "./Flow";
import { RowsPanel } from "./RowsPanel";
import type { SliceState } from "./types";
import { currentStep, money, steps, verdict } from "./view";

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

  return (
    <main className="page">
      <header className="top">
        <p className="slice">
          <strong>State tuition grant</strong> Moving one function at a time from DB2 to SQL Server. This one: <code>PUT /api/certifications</code>
        </p>
        <button className="quiet" disabled={busy} onClick={async () => {
          if (await act("POST", "/api/reset", undefined, undefined, "The sample data is back as it was.")) setFormKey((k) => k + 1);
        }}>
          Reset sample data
        </button>
      </header>

      <section className="verdict">
        <h1>{onNew ? "Enrollment certification runs on the new service. Can we still go back?" : "Can enrollment certification leave the old system today?"}</h1>
        <div className="call">
          <p className={v.good ? "stamp good" : "stamp bad"}>{v.stamp}</p>
          <p className="reason">{v.text}</p>
          {onNew ? (
            <button className={v.good ? "" : "warn"} disabled={busy} onClick={() => act("POST", "/api/switch", { to: "old", epoch: state.epoch }, lead, "Writes go to the old system again. Nothing was lost.")}>
              Switch back to the old system
            </button>
          ) : (
            <button className={v.good ? "" : "warn"} disabled={busy} onClick={() => act("POST", "/api/switch", { to: "new", epoch: state.epoch }, lead, "The new service owns the writes. DB2 gets a copy of each one.")}>
              Switch writes to the new service
            </button>
          )}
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

      <nav aria-label="Guided path" className="guide">
        <p>{step < steps.length ? "Walk through the hard part:" : "Path done. Now try 7.5 credits, another failure, or the old job by hand."}</p>
        <ol>
          {steps.map((s, i) => (
            <li key={s.do} className={i < step ? "done" : i === step ? "now" : ""} aria-current={i === step ? "step" : undefined}>
              <strong>{s.do}</strong>
              <span>{s.see}</span>
            </li>
          ))}
        </ol>
      </nav>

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

      <footer>All students, colleges and amounts are invented. Two separate database files stand in for DB2 and SQL Server. Every visitor works on the same sample.</footer>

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
