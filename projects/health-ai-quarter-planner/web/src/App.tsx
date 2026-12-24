import { useCallback, useEffect, useRef, useState } from "react";
import { getPlan, getSample } from "./api";
import { Agreements } from "./Agreements";
import { Data } from "./Data";
import { PlanPage } from "./PlanPage";
import type { Plan, Portfolio } from "./types";

const KEY = "ai-quarter-plan";
const TABS = { plan: "Monday plan", agreements: "Agreements", data: "Your numbers" } as const;
type Tab = keyof typeof TABS;

function saved(): Portfolio | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) || "null");
  } catch {
    return null;
  }
}

export function App() {
  const [portfolio, setPortfolio] = useState<Portfolio | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [past, setPast] = useState<Portfolio[]>([]);
  const [tab, setTab] = useState<Tab>("plan");
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const turn = useRef(0);

  // Only the newest request may change the screen, and a refused change leaves the last good plan in place.
  const show = useCallback(async (next: Portfolio, before: Portfolio | null): Promise<boolean> => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    try {
      const result = await getPlan(next, before);
      if (mine !== turn.current) return false;
      setPortfolio(next);
      setPlan(result);
      sessionStorage.setItem(KEY, JSON.stringify(next));
      return true;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const reset = useCallback(async () => {
    try {
      const sample = await getSample();
      if (await show(sample, null)) {
        setPast([]);
        setSelected(null);
      }
    } catch (e) {
      setBusy(false);
      setError((e as Error).message);
    }
  }, [show]);

  useEffect(() => {
    const old = saved();
    if (old) show(old, null).then((ok) => { if (!ok) reset(); });
    else reset();
  }, [show, reset]);

  const change = useCallback(async (next: Portfolio) => {
    if (!portfolio) return false;
    const ok = await show(next, portfolio);
    if (ok) setPast((p) => [...p.slice(-19), portfolio]);
    return ok;
  }, [portfolio, show]);

  const undo = async () => {
    const back = past[past.length - 1];
    if (back && await show(back, portfolio)) setPast((p) => p.slice(0, -1));
  };

  return (
    <>
      <header>
        <div className="brand">AI quarter plan <span>data use agreements, people and dates in one decision</span></div>
        <nav>
          {(Object.keys(TABS) as Tab[]).map((t) =>
            <button key={t} className={t === tab ? "tab on" : "tab"} aria-current={t === tab} onClick={() => setTab(t)}>{TABS[t]}</button>)}
        </nav>
        <div className="tools">
          <button onClick={undo} disabled={!past.length || busy}>Undo</button>
          <button onClick={reset} disabled={busy}>Reset sample data</button>
        </div>
      </header>
      <main aria-busy={busy}>
        {error && <div className="error" role="alert">{error.split("\n").map((l) => <div key={l}>{l}</div>)}
          {!portfolio && <button onClick={reset}>Try again</button>}</div>}
        {busy && <div className="busy" role="status">Working out the plan</div>}
        {portfolio && plan && tab === "plan" &&
          <PlanPage portfolio={portfolio} plan={plan} busy={busy} selected={selected} onSelect={setSelected} onChange={change} />}
        {portfolio && tab === "agreements" &&
          <Agreements portfolio={portfolio} busy={busy} onChange={change} onDone={() => setTab("plan")} />}
        {portfolio && tab === "data" && <Data portfolio={portfolio} busy={busy} onChange={change} onDone={() => setTab("plan")} />}
      </main>
      <footer>All agreements, agencies, work and figures in the sample are invented. Your plan is kept in this browser
        tab. The server works on it in memory and writes no file.</footer>
    </>
  );
}
