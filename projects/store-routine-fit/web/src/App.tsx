import { useCallback, useEffect, useRef, useState } from "react";
import { call, Problem } from "./api";
import { DayScreen } from "./DayScreen";
import { ReleaseScreen } from "./ReleaseScreen";
import { RoutineScreen } from "./RoutineScreen";
import { StoresScreen } from "./StoresScreen";
import type { Advice, Evaluation, Scenario } from "./types";
import { HOLD, type Picks } from "./view";

const KEY = "store-routine-fit/1";
type Saved = { scenario: Scenario; own: Picks };
type Tab = "release" | "day" | "routine" | "stores";
const TABS: [Tab, string][] = [["release", "Release"], ["day", "Store day"], ["routine", "Routine steps"], ["stores", "Stores and money"]];

function load(): Saved | null {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}
function save(s: Saved) {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch { /* private window: the scenario lives as long as the tab */ }
}

export function App() {
  const [scenario, setScenario] = useState<Scenario | null>(null);
  const [own, setOwn] = useState<Picks>({});
  const [evals, setEvals] = useState<Record<string, Evaluation>>({});
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const [tab, setTab] = useState<Tab>("release");
  const [store, setStore] = useState("");
  const [version, setVersion] = useState(0);
  const running = useRef<AbortController | null>(null);

  const work = useCallback(async (sc: Scenario, fresh: boolean) => {
    running.current?.abort();
    const stop = new AbortController();
    running.current = stop;
    setProblems([]);
    setAdvice(null);
    if (fresh) setEvals({});
    try {
      if (fresh) {
        await Promise.all(sc.stores.map(async (s) => {
          const body = { store: s, routine: sc.routine, assumptions: sc.assumptions };
          const e = await call<Evaluation>("/api/store", body, stop.signal);
          if (!stop.signal.aborted) setEvals((old) => ({ ...old, [s.name]: e }));
        }));
      }
      const a = await call<Advice>("/api/advice", sc, stop.signal);
      if (!stop.signal.aborted) setAdvice(a);
    } catch (e) {
      if (!stop.signal.aborted) setProblems(e instanceof Problem ? e.lines : [String(e)]);
    }
  }, []);

  const start = useCallback((sc: Scenario, picks: Picks) => {
    setScenario(sc);
    setOwn(picks);
    setVersion((v) => v + 1);
    setStore((name) => (sc.stores.some((s) => s.name === name) ? name : sc.stores[0].name));
    void work(sc, true);
  }, [work]);

  const reset = useCallback(async () => {
    try {
      localStorage.removeItem(KEY);
    } catch { /* nothing was kept */ }
    try {
      const sc = await call<Scenario>("/api/sample");
      setStore("");
      start(sc, {});
    } catch (e) {
      setProblems(e instanceof Problem ? e.lines : [String(e)]);
    }
  }, [start]);

  useEffect(() => {
    const saved = load();
    if (saved?.scenario?.stores?.length && saved.scenario.routine?.steps) start(saved.scenario, saved.own ?? {});
    else void reset();
    return () => running.current?.abort();
  }, [start, reset]);

  if (!scenario) {
    return <main><p>{problems.length ? problems.join(" ") : "Loading the stores…"}</p>
      {problems.length > 0 && <button onClick={reset}>Try again</button>}</main>;
  }

  const picks: Picks = Object.fromEntries(scenario.stores.map((s) =>
    [s.name, own[s.name] ?? advice?.picks.find((p) => p.store === s.name)?.option ?? HOLD]));

  const apply = async (sc: Scenario) => {
    // The server checks the change before it replaces what is on screen; a refusal keeps the form open.
    await call("/api/check", sc);
    save({ scenario: sc, own: {} });
    start(sc, {});
    setTab("release");
  };
  const limits = (change: Partial<Scenario>) => {
    const sc = { ...scenario, ...change };
    setScenario(sc);
    save({ scenario: sc, own });
    void work(sc, false);
  };
  const pick = (name: string, id: string | null) => {
    const next = { ...own };
    if (id === null || id === advice?.picks.find((p) => p.store === name)?.option) delete next[name];
    else next[name] = id;
    setOwn(next);
    save({ scenario, own: next });
  };
  const openDay = (name: string) => {
    setStore(name);
    setTab("day");
    window.scrollTo(0, 0);
  };

  return (
    <>
      <header>
        <div>
          <strong>Store routine fit</strong>
          <span>New routine: {scenario.routine.name}</span>
        </div>
        <button className="quiet" onClick={() => { setTab("release"); void reset(); }}>Reset sample data</button>
      </header>
      <nav>
        {TABS.map(([id, label]) => (
          <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => setTab(id)}>{label}</button>
        ))}
      </nav>
      <main>
        {problems.length > 0 && (
          <div className="alert" role="alert">{problems.map((p) => <p key={p}>{p}</p>)}
            <button onClick={() => work(scenario, true)}>Try again</button></div>
        )}
        {tab === "release" && <ReleaseScreen key={version} {...{ scenario, evals, advice, picks, own, limits, pick, openDay }}
          clear={() => { setOwn({}); save({ scenario, own: {} }); }} />}
        {tab === "day" && <DayScreen key={`${version}${store}`} {...{ scenario, evals, picks, store, pick }}
          setStore={setStore} back={() => setTab("release")} />}
        {tab === "routine" && <RoutineScreen key={version} scenario={scenario} apply={apply} />}
        {tab === "stores" && <StoresScreen key={version} scenario={scenario} apply={apply} />}
      </main>
      <footer>All stores, staff and figures are invented. Your changes stay in this browser.</footer>
    </>
  );
}
