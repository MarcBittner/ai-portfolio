import { useCallback, useEffect, useRef, useState } from "react";
import { api, message } from "./api";
import { AppPage } from "./AppPage";
import { BoardPage } from "./BoardPage";
import { NewApp } from "./NewApp";
import { RulesPage } from "./RulesPage";
import { type Move, moveDays, moves, restore } from "./state";
import type { Board, Rules, State } from "./types";

const KEY = "staff-app-production-intake.1";
export type Change = (next: (s: State) => State) => void;

function save(state: State | null) {
  try {
    if (state) localStorage.setItem(KEY, JSON.stringify(state));
    else localStorage.removeItem(KEY);
  } catch { /* A full or blocked store only means the work is gone after a reload. */ }
}
function saved(): string | null {
  try { return localStorage.getItem(KEY); } catch { return null; }
}

export function App() {
  const [start, setStart] = useState<{ state: State; rules: Rules; model: boolean } | null>(null);
  const [state, setState] = useState<State | null>(null);
  const [board, setBoard] = useState<Board | null>(null);
  const [moved, setMoved] = useState<Move[]>([]);
  const [error, setError] = useState("");
  const [route, setRoute] = useState(location.hash.slice(2));
  const shown = useRef<Board | null>(null);
  const turn = useRef(0);

  const refresh = useCallback(async (next: State, fallback: State | null) => {
    const mine = ++turn.current;
    try {
      const b = await api.board(next);
      if (mine !== turn.current) return;
      if (fallback) setMoved(moves(shown.current, b));
      shown.current = b;
      setBoard(b);
      setError("");
      save(next);
    } catch (e) {
      if (mine !== turn.current) return;
      setError(message(e));
      if (fallback) setState(fallback);
    }
  }, []);

  const load = useCallback(async (forget: boolean) => {
    turn.current++; // An answer still on its way must not bring back what is being reset.
    try {
      const s = await api.start();
      if (forget) save(null);
      const mine = restore(saved(), s.state);
      setStart(s);
      setMoved([]);
      const first = mine ?? s.state;
      setState(first);
      shown.current = null;
      try {
        setBoard(shown.current = await api.board(first));
        setError("");
      } catch (e) {
        if (!mine) throw e;
        save(null);
        setState(s.state);
        setBoard(shown.current = await api.board(s.state));
      }
    } catch (e) { setError(message(e)); }
  }, []);

  useEffect(() => {
    void load(false);
    const go = () => { setRoute(location.hash.slice(2)); scrollTo(0, 0); };
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, [load]);

  const change: Change = (next) => {
    if (!state) return;
    const after = next(state);
    setState(after);
    void refresh(after, state);
  };

  const page = route.startsWith("app/") ? "app" : route === "new" || route === "rules" ? route : "board";
  const nav = (to: string, label: string) =>
    <a href={`#/${to}`} aria-current={page === (to || "board") ? "page" : undefined}>{label}</a>;

  return (
    <>
      <header className="top">
        <a className="brand" href="#/">Staff app intake</a>
        <nav>{nav("", "Decisions")}{nav("new", "Check an app")}{nav("rules", "Rules")}</nav>
        <div className="tools">
          {state && <span>Today is <b>{state.today}</b></span>}
          <button onClick={() => change((s) => ({ ...s, today: moveDays(s.today, 30) }))} disabled={!state}>Move 30 days on</button>
          <button onClick={() => { location.hash = "#/"; void load(true); }}>Reset sample data</button>
        </div>
      </header>
      <main>
        {error && <p role="alert" className="alert">{error}</p>}
        {!state || !board || !start ? !error && <p>Reading the source of every app…</p> : (
          <>
            {moved.length > 0 && (
              <section className="moved" role="status">
                <b>Your last change moved {moved.length === 1 ? "one decision" : `${moved.length} decisions`}</b>
                <ul>{moved.map((m) => <li key={m.name}>{m.name}: {m.from} → <b>{m.to}</b></li>)}</ul>
                <button className="link" onClick={() => setMoved([])}>Hide</button>
              </section>
            )}
            {page === "board" && <BoardPage state={state} board={board} change={change} onError={setError} />}
            {page === "app" && <AppPage key={route} id={route.slice(4)} state={state} change={change} model={start.model} />}
            {page === "new" && <NewApp state={state} change={change} />}
            {page === "rules" && <RulesPage state={state} rules={start.rules} change={change} />}
          </>
        )}
      </main>
      <footer>Every app, person and number here is invented. Your changes stay in this browser. The server keeps nothing.</footer>
    </>
  );
}
