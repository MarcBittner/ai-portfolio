import { useCallback, useEffect, useRef, useState } from "react";
import { getPlan, getSample } from "./api";
import { Agreements } from "./Agreements";
import { Data } from "./Data";
import { PlanPage } from "./PlanPage";
import type { Plan, Portfolio } from "./types";

const KEY = "ai-quarter-plan";
type Tab = "plan" | "agreements" | "data";
const TABS: { id: Tab; label: string }[] = [
  { id: "plan", label: "Monday plan" }, { id: "agreements", label: "Agreements" }, { id: "data", label: "Your numbers" }];

// The open tab is in the address, so Back and reload lead where the reader expects.
const tabInAddress = (): Tab => TABS.find((t) => `#${t.id}` === window.location.hash)?.id ?? "plan";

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
  const [tab, setTab] = useState<Tab>(tabInAddress);
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const turn = useRef(0);
  const alert = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const moved = () => { setTab(tabInAddress()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", moved);
    return () => window.removeEventListener("hashchange", moved);
  }, []);
  useEffect(() => { if (error) alert.current?.scrollIntoView({ block: "center" }); }, [error]);
  const go = (t: Tab) => { window.location.hash = t; };

  // Only the newest request may change the screen, and a refused change leaves the last good plan in place.
  const show = useCallback(async (next: Portfolio, before: Portfolio | null): Promise<boolean> => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    try {
      const result = await getPlan(next, before);
      if (mine !== turn.current) return false;
      setPortfolio(result.portfolio);
      setPlan(result);
      try {
        sessionStorage.setItem(KEY, JSON.stringify(result.portfolio));
      } catch {
        // No room or no permission to store: the plan still works, it is only not there after a reload.
      }
      return true;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const reset = useCallback(async () => {
    setBusy(true);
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
          {TABS.map((t) => <button key={t.id} className={t.id === tab ? "tab on" : "tab"}
            aria-current={t.id === tab ? "page" : undefined} onClick={() => go(t.id)}>{t.label}</button>)}
        </nav>
        <div className="tools">
          <button onClick={undo} disabled={!past.length || busy}>Undo</button>
          <button onClick={reset} disabled={busy}>Reset sample data</button>
        </div>
      </header>
      <main aria-busy={busy}>
        {error && <div className="error" role="alert" ref={alert}>{error.split("\n").map((l) => <div key={l}>{l}</div>)}
          {!portfolio && <button onClick={reset}>Try again</button>}</div>}
        {busy && <div className="busy" role="status">Working out the plan</div>}
        {portfolio && plan && tab === "plan" &&
          <PlanPage portfolio={portfolio} plan={plan} busy={busy} selected={selected} onSelect={setSelected} onChange={change} />}
        {/* Both stay in place while hidden, so half-pasted text is still there after a look at the plan. */}
        {portfolio && <div hidden={tab !== "agreements"}>
          <Agreements portfolio={portfolio} busy={busy} onChange={change} onDone={() => go("plan")} /></div>}
        {portfolio && <div hidden={tab !== "data"}>
          <Data portfolio={portfolio} busy={busy} onChange={change} onDone={() => go("plan")} /></div>}
      </main>
      <footer>All agreements, agencies, work and figures in the sample are invented. Your plan is kept in this browser
        tab. The server works on it in memory and writes no file. This is a planning aid, not legal advice.</footer>
    </>
  );
}
