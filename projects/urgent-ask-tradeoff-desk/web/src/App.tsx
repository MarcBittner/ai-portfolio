import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Backlog } from "./Backlog";
import { Decide } from "./Decide";
import { Team } from "./Team";
import type { Coverage, Decision, Evaluation, Move, Options, Plan } from "./types";

const KEY = "urgent-ask-plan-v1";
const TABS = ["Decide", "Team and weeks", "Your backlog"] as const;

function stored(): Plan | null {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

function keep(plan: Plan | null) {
  try {
    if (plan) localStorage.setItem(KEY, JSON.stringify(plan));
    else localStorage.removeItem(KEY);
  } catch {
    // Private windows can refuse storage. The plan then lives until the tab closes.
  }
}

export function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Decide");
  const [plan, setPlan] = useState<Plan | null>(stored);
  const [moves, setMoves] = useState<Move[]>([]);
  const [seen, setSeen] = useState<Evaluation | null>(null);
  const [options, setOptions] = useState<Options | null>(null);
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const [decision, setDecision] = useState<Decision | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);

  const edit = useCallback((next: Plan) => {
    keep(next);
    setPlan(next);
    setMoves([]);
    setOptions(null);
    setDecision(null);
    setError("");
  }, []);

  const reset = useCallback(async () => {
    try {
      const sample = await call<Plan>("sample");
      edit(sample);
      keep(null);
      setTab("Decide");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [edit]);

  useEffect(() => {
    if (!plan) void reset();
  }, [plan, reset]);

  useEffect(() => {
    if (!plan) return;
    const mine = ++latest.current;
    const wait = setTimeout(async () => {
      try {
        const [e, c] = await Promise.all([
          call<Evaluation>("evaluate", { plan, moves }), call<Coverage>("coverage", { plan }),
        ]);
        if (mine !== latest.current) return;
        setSeen(e);
        setCoverage(c);
        setError("");
      } catch (e) {
        if (mine === latest.current) setError((e as Error).message);
      }
    }, 200);
    return () => clearTimeout(wait);
  }, [plan, moves]);

  const search = async () => {
    if (!plan) return;
    setBusy(true);
    const mine = latest.current;
    try {
      const found = await call<Options>("options", { plan });
      if (mine === latest.current) setOptions(found);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const decide = async (body: { accepted_by?: string; decline?: boolean }) => {
    try {
      const done = await call<Decision>("commit", { plan, moves: body.decline ? [] : moves, ...body });
      edit(done.plan);
      setDecision(done);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <main>
      <header>
        <div>
          <h1>Urgent ask trade-off desk</h1>
          <p>Before you say yes: which promised date breaks, who it hangs on, and what to trade.</p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <nav aria-label="Screens">
        {TABS.map((t) => (
          <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>
      {error && <p role="alert">{error}</p>}
      {!plan || !seen ? <p className="wait">Working out the plan.</p> : (
        <>
          {tab === "Decide" && (
            <Decide {...{ plan, seen, moves, options, decision, busy, edit, search, decide, setMoves }}
              toTeam={() => setTab("Team and weeks")} />
          )}
          {tab === "Team and weeks" && <Team {...{ plan, seen, coverage, edit }} toDecide={() => setTab("Decide")} />}
          {tab === "Your backlog" && <Backlog {...{ plan, edit }} toDecide={() => setTab("Decide")} />}
        </>
      )}
      <footer>All people, teams and work here are invented. Your changes stay in this browser.</footer>
    </main>
  );
}
