import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Exports } from "./Exports";
import { Matrix } from "./Matrix";
import { Plan } from "./Plan";
import type { Report, Work } from "./types";
import { headline, restore, runbook } from "./view";

const KEY = "attacker-lockout-planner";
type Sample = { documents: Work["documents"]; draft: string[] };

export function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [keep, setKeep] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [advice, setAdvice] = useState("");
  const [copied, setCopied] = useState("");
  const latest = useRef(0);

  const check = useCallback(async (next: Work): Promise<boolean> => {
    const mine = ++latest.current;
    setBusy(true); setError(""); setAdvice(""); setCopied("");
    try {
      const got = await call<Report>("/api/check", next);
      if (mine !== latest.current) return false;
      setWork(next); setReport(got);
      try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* A blocked store only means a reload starts from the sample. */ }
      return true;
    } catch (e) {
      if (mine === latest.current) setError((e as Error).message);
      return false;
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }, []);

  const sample = useCallback(async () => {
    setError("");
    try {
      const s = await call<Sample>("/api/sample");
      setKeep([]);
      await check({ documents: s.documents, plan: s.draft });
    } catch (e) {
      setError((e as Error).message);
    }
  }, [check]);

  const begin = useCallback(async () => {
    let stored: Work | null = null;
    try { stored = restore(localStorage.getItem(KEY)); } catch { /* same as above */ }
    if (!stored || !(await check(stored))) await sample();
  }, [check, sample]);

  useEffect(() => void begin(), [begin]);

  async function propose() {
    if (!work) return;
    const mine = ++latest.current;
    setBusy(true); setError(""); setAdvice("");
    try {
      const got = await call<{ plan: string[] | null; why: string }>("/api/plan", { documents: work.documents, keep });
      if (mine !== latest.current) return;
      if (got.plan) await check({ ...work, plan: got.plan }); else setAdvice(got.why);
    } catch (e) {
      if (mine === latest.current) setError((e as Error).message);
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }

  async function copy() {
    if (!report) return;
    try {
      await navigator.clipboard.writeText(runbook(report));
      setCopied("Copied. Nothing was run.");
    } catch {
      setCopied("This browser does not allow copying. Open a step to see its commands.");
    }
  }

  const h = report && headline(report);
  return (
    <>
      <header><strong>Attacker lockout planner</strong><button onClick={sample}>Reset sample data</button></header>
      <main>
        <h1>Does this containment plan really lock the attacker out?</h1>
        <p className="lead">For the cloud engineer in an incident. A build key leaked at a parcel company, and the attacker went from AWS towards GitHub, Azure and GCP.
          The page plays your steps in order against an attacker who reacts at once, and shows what still works after each one. Nothing here touches a real account. All data is invented.</p>
        {error && <p className="error" role="alert">{error} {!report && <button onClick={begin}>Try again</button>}</p>}
        {!report && !error && <p>Reading the exports…</p>}
        {report && work && h && (
          <>
            <section className={`verdict ${h.ok ? "ok" : "bad"}`} aria-live="polite" aria-busy={busy}>
              <div><h2>{h.title}</h2><p>{h.detail}</p>
                {report.evidence.filter((e) => e.state === "lost").map((e) => <p key={e.host}><b>Memory of {e.host} is lost.</b> It was cut off or stopped before the capture.</p>)}
              </div>
              <div className="ask">
                <fieldset><legend>Must stay up (short restarts are fine)</legend>
                  {report.services.map((s) => (
                    <label key={s}><input type="checkbox" checked={keep.includes(s)} onChange={(e) => setKeep(e.target.checked ? [...keep, s] : keep.filter((k) => k !== s))} />{s}</label>))}
                </fieldset>
                <button className="primary" disabled={busy} onClick={propose}>Propose a plan that locks out</button>
                {advice && <p className="error" role="alert">{advice}</p>}
              </div>
            </section>
            {report.warnings.length > 0 && <ul className="error">{report.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
            <Matrix report={report} />
            <Plan report={report} plan={work.plan} busy={busy} onPlan={(plan) => check({ ...work, plan })} />
            <p className="row"><button onClick={copy} disabled={!report.steps.length}>Copy the commands of this plan</button><span role="status">{copied}</span></p>
            <section>
              <h2>Before it goes back to production</h2>
              <p>Read from the state after your last step.</p>
              <ul className="gate">{report.gate.map((g) => (
                <li key={g.title} className={g.ok ? "ok" : "bad"}><b>{g.ok ? "Met" : "Open"}: {g.title}</b><span>{g.detail}</span></li>))}</ul>
            </section>
            <Exports documents={work.documents} busy={busy} error={error} onUse={(documents) => check({ documents, plan: [] })} />
          </>)}
      </main>
    </>
  );
}
