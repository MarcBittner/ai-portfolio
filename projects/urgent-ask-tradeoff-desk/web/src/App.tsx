import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Backlog } from "./Backlog";
import { Decide } from "./Decide";
import { Team } from "./Team";
import type { Coverage, Decision, Evaluation, Move, Options, Plan } from "./types";
import { readPlan } from "./view";

const KEY = "urgent-ask-plan-v1";
const NOTE = "urgent-ask-note-v1";
const TABS = [
  { slug: "decide", label: "Decide" },
  { slug: "team", label: "Team and weeks" },
  { slug: "backlog", label: "Your backlog" },
];

function stored(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function storedNote(): Decision | null {
  try {
    const d = JSON.parse(stored(NOTE) ?? "null");
    return typeof d?.note === "string" && readPlan(stored(KEY)) ? d : null;
  } catch {
    return null;
  }
}

function keep(key: string, value: unknown) {
  try {
    if (value) localStorage.setItem(key, JSON.stringify(value));
    else localStorage.removeItem(key);
  } catch {
    // Private windows can refuse storage. The plan then lives until the tab closes.
  }
}

const tabNow = () => TABS.find((t) => `#${t.slug}` === location.hash)?.slug ?? "decide";

export function App() {
  const [tab, setTab] = useState(tabNow);
  const [plan, setPlan] = useState<Plan | null>(() => readPlan(stored(KEY)));
  const [moves, setMoves] = useState<Move[]>([]);
  const [seen, setSeen] = useState<Evaluation | null>(null);
  const [options, setOptions] = useState<Options | null>(null);
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const [decision, setDecision] = useState<Decision | null>(storedNote);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [fresh, setFresh] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const latest = useRef(0);

  // Each screen has its own address, so that Back goes to the last screen and not out of the app.
  const go = useCallback((slug: string) => {
    if (slug !== tabNow()) history.pushState(null, "", `#${slug}`);
    setTab(slug);
    window.scrollTo(0, 0);
  }, []);
  useEffect(() => {
    const back = () => setTab(tabNow());
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  const edit = useCallback((next: Plan) => {
    keep(KEY, next);
    keep(NOTE, null);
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
      keep(KEY, null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [edit]);

  useEffect(() => {
    if (!plan) void reset();
  }, [plan, reset, attempt]);

  useEffect(() => {
    if (!plan) return;
    const mine = ++latest.current;
    setFresh(false);
    const wait = setTimeout(async () => {
      try {
        const [e, c] = await Promise.all([
          call<Evaluation>("evaluate", { plan, moves }), call<Coverage>("coverage", { plan }),
        ]);
        if (mine !== latest.current) return;
        setSeen(e);
        setCoverage(c);
        setFresh(true);
        setError("");
      } catch (e) {
        if (mine === latest.current) setError((e as Error).message);
      }
    }, 200);
    return () => clearTimeout(wait);
  }, [plan, moves, attempt]);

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
      keep(NOTE, done);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <main>
      <header>
        <div>
          <h1>Urgent ask trade-off desk</h1>
          <p>For the head of a cloud engineering team with an urgent request: which promised dates break, who they hang on, what to trade.</p>
        </div>
        <button className="quiet" onClick={() => { go("decide"); void reset(); }}>Reset sample data</button>
      </header>
      <nav aria-label="Screens">
        {TABS.map((t) => (
          <button key={t.slug} aria-current={t.slug === tab ? "page" : undefined} onClick={() => go(t.slug)}>{t.label}</button>
        ))}
      </nav>
      {error && (
        <div role="alert" className="alert">
          <span>{error}</span>
          {!fresh && <button className="small" onClick={() => setAttempt((n) => n + 1)}>Try again</button>}
        </div>
      )}
      {!plan || !seen ? <p className="wait">{error ? "There is no plan to show yet." : "Working out the plan."}</p> : (
        <>
          {tab === "decide" && (
            <Decide {...{ plan, seen, moves, options, decision, busy, fresh, edit, search, decide, setMoves }}
              toTeam={() => go("team")} />
          )}
          {tab === "team" && <Team {...{ plan, seen, coverage, edit }} toDecide={() => go("decide")} />}
          {tab === "backlog" && <Backlog {...{ plan, edit }} toDecide={() => go("decide")} />}
        </>
      )}
      <footer>All people, teams and work here are invented. Your changes stay in this browser.</footer>
    </main>
  );
}
