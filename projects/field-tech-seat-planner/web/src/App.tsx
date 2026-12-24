import { useCallback, useEffect, useRef, useState } from "react";
import { getPlan, getSample } from "./api";
import { Decision } from "./Decision";
import { Offices } from "./Offices";
import { OwnData } from "./OwnData";
import { Playbook } from "./Playbook";
import type { Plan, Scenario } from "./types";
import { savingLine, usd } from "./view";

const KEY = "seat-planner-v1";
const TABS = ["Decision", "Offices", "Ticket playbook", "Your data"] as const;

function saved(): Scenario | null {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

function keep(s: Scenario | null) {
  try {
    if (s) localStorage.setItem(KEY, JSON.stringify(s));
    else localStorage.removeItem(KEY);
  } catch {
    // Private windows and full storage: the page still works, it only forgets on reload.
  }
}

export function App() {
  const [scenario, setScenario] = useState<Scenario | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [picked, setPicked] = useState<{ city: string | null } | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Decision");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [round, setRound] = useState(0);
  const [version, setVersion] = useState(0);

  const reset = useCallback(async () => {
    setError("");
    try {
      const s = await getSample();
      keep(null);
      setPicked(null);
      setTab("Decision");
      setVersion((v) => v + 1);
      setScenario(s);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    const s = saved();
    if (s) setScenario(s);
    else void reset();
  }, [reset]);

  useEffect(() => {
    if (!scenario) return;
    const c = new AbortController();
    setBusy(true);
    const wait = setTimeout(() => {
      getPlan(scenario, c.signal).then(
        (p) => {
          if (c.signal.aborted) return;
          setPlan(p); setError(""); setBusy(false);
        },
        (e: Error) => {
          if (c.signal.aborted) return;
          setError(e.message); setBusy(false);
        },
      );
    }, 200);
    return () => { clearTimeout(wait); c.abort(); };
  }, [scenario, round]);

  function change(update: Partial<Scenario>) {
    if (!scenario) return;
    const next = { ...scenario, ...update };
    keep(next);
    setPicked(null);
    setScenario(next);
  }

  const retry = () => (scenario ? setRound((r) => r + 1) : void reset());
  const at = plan?.options.find((o) => o.city === (picked ? picked.city : plan.advice.city)) ?? plan?.options[0];

  return (
    <>
      <header>
        <strong>Field Tech Seat Planner</strong>
        {scenario && (
          <label>
            Seat in question{" "}
            <select value={scenario.leaver ?? ""} onChange={(e) => change({ leaver: e.target.value || null })}>
              {scenario.team.map((t) => <option key={t.seat} value={t.seat}>{t.seat}, {t.home}</option>)}
              <option value="">None: price one more seat</option>
            </select>
          </label>
        )}
        <button className="quiet" onClick={() => void reset()}>Reset sample data</button>
      </header>
      <main>
        {error && <p className="alert" role="alert">{error}{plan ? " The page still shows the last plan that worked." : ""} <button onClick={retry}>Try again</button></p>}
        {!plan && !error && <p>Working out the plan…</p>}
        {plan && scenario && at && (
          <>
            <Answer plan={plan} scenario={scenario} busy={busy} />
            <nav aria-label="Views">
              {TABS.map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>{t}</button>)}
            </nav>
            <div key={version}>
              {tab === "Decision" && (
                <Decision scenario={scenario} plan={plan} shown={at} show={(city) => setPicked({ city })}
                  setRule={(k, v) => change({ rules: { ...scenario.rules, [k]: v } })} />
              )}
              {tab === "Offices" && <Offices plan={plan} shown={at} reference={plan.options.find((o) => o.city === plan.advice.reference)!} />}
              {tab === "Ticket playbook" && <Playbook plan={plan} setRoute={(c, r) => change({ playbook: { ...scenario.playbook, [c]: r } })} />}
              {tab === "Your data" && (
                <OwnData scenario={scenario} use={(got, tickets) => change({
                  offices: got.offices, team: got.team, tickets_csv: tickets,
                  leaver: got.team.some((t) => t.seat === scenario.leaver) ? scenario.leaver : null,
                })} />
              )}
            </div>
          </>
        )}
      </main>
      <footer>Invented sample company. Drive times are estimates from straight-line distance.</footer>
    </>
  );
}

function Answer({ plan, scenario, busy }: { plan: Plan; scenario: Scenario; busy: boolean }) {
  const { advice, log } = plan;
  const dialog = useRef<HTMLDialogElement>(null);
  const [copied, setCopied] = useState("");
  const leaver = scenario.team.find((t) => t.seat === scenario.leaver);
  async function copy() {
    try {
      await navigator.clipboard.writeText(plan.note);
      setCopied("Copied");
    } catch {
      setCopied("This browser blocked copying. Select the text instead.");
    }
  }
  return (
    <section className={`answer${advice.passes ? "" : " none"}`} aria-busy={busy}>
      <p className="ask">
        {leaver ? `Technician ${leaver.seat} in ${leaver.home} gives notice. Refill the seat, move it, or close it?` : "Would one more field technician pay for itself, and where?"}
      </p>
      <div aria-live="polite">
        <h1>{advice.title}</h1>
        <p className="saving">{savingLine(advice)}</p>
        {advice.blocked && (
          <p className="blocked">
            <b>Refused:</b> {advice.blocked.city ? `a seat in ${advice.blocked.city}` : "having no seat"} would be {usd(advice.blocked.saving)} a year cheaper, but {advice.blocked.why}.
          </p>
        )}
        <ul>{[...advice.todo, ...advice.reasons].map((r) => <li key={r}>{r}</li>)}</ul>
      </div>
      <div className="bar">
        <button onClick={() => { setCopied(""); dialog.current?.showModal(); }}>Decision note</button>
        <small>
          {log.tickets.toLocaleString("en-US")} on-site tickets, {log.first} to {log.last}{log.rejected_count ? `, ${log.rejected_count} rows not used` : ""}
          {busy ? ". Working out the change…" : ""}
        </small>
      </div>
      <dialog ref={dialog} aria-label="Decision note">
        <pre>{plan.note}</pre>
        <div className="bar">
          <button onClick={copy}>Copy decision note</button>
          <button className="quiet" onClick={() => dialog.current?.close()}>Close</button>
          <span role="status">{copied}</span>
        </div>
      </dialog>
    </section>
  );
}
