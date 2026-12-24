import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { BoardView } from "./BoardView";
import { OwnData } from "./OwnData";
import { ServiceView } from "./ServiceView";
import type { Board, Own, Roster, Service } from "./types";
import { pageOf, sameServices } from "./view";

type State = { services: Service[]; roster: Roster; own: Own | null };
const KEY = "pager-takeover-gate";

function remembered(): State | null {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? "null");
  } catch {
    return null;
  }
}

export default function App() {
  const [state, setState] = useState<State | null>(null);
  const [shipped, setShipped] = useState<Service[]>([]);
  const [model, setModel] = useState(false);
  const [board, setBoard] = useState<Board | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(pageOf(location.hash));
  const [undone, setUndone] = useState(0);
  const turn = useRef(0);
  const good = useRef<State | null>(null);
  // What the reader asked for last, also while its answer is on the way: a second change builds on it.
  const wanted = useRef<State | null>(null);

  const go = (to: string) => { location.hash = to; };
  useEffect(() => {
    const on = () => { setPage(pageOf(location.hash)); setError(""); window.scrollTo(0, 0); };
    on();
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);

  const replay = useCallback(async (next: State): Promise<boolean> => {
    const mine = ++turn.current;
    wanted.current = next;
    setBusy(true);
    setError("");
    try {
      const b = await api.replay(next);
      if (mine !== turn.current) return false;
      setBoard(b);
      setState(next);
      good.current = next;
      try {
        sessionStorage.setItem(KEY, JSON.stringify(next));
      } catch { /* a large upload does not fit; it then lasts until the page is reloaded */ }
      return true;
    } catch (e) {
      if (mine === turn.current) {
        setError((e as Error).message);
        wanted.current = good.current;
        setUndone((n) => n + 1);
      }
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const change = (edit: (s: State) => State) => replay(edit(wanted.current!));

  const load = useCallback(async (fresh: boolean) => {
    try {
      const s = await api.sample();
      setShipped(s.services);
      setModel(s.model);
      const first = { services: s.services, roster: s.roster, own: null };
      const kept = fresh ? null : remembered();
      if (!(await replay(kept ?? first)) && kept) await replay(first);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [replay]);
  useEffect(() => { void load(false); }, [load]);

  const reset = () => { sessionStorage.removeItem(KEY); go(""); void load(true); };
  const service = state?.services.find((s) => s.name === page);
  const result = board?.services.find((s) => s.name === page);

  return (
    <>
      <header className="top">
        <a href="#" className="brand">Pager takeover gate</a>
        <nav>
          <a href="#" aria-current={page === "" ? "page" : undefined}>Board</a>
          <a href="#own-data" aria-current={page === "own-data" ? "page" : undefined}>Use your own data</a>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      {error && <p className="error floating" role="alert">{error} {board
        ? <button onClick={() => setError("")}>Close</button> : <button onClick={() => { setError(""); void load(false); }}>Try again</button>}</p>}
      <main aria-busy={busy}>
        {!state || !board ? !error && <p className="loading">Replaying last quarter's alarms…</p>
          : page === "own-data" ? (
            <OwnData model={model} start={state.own ? { ...state.services[0], ...state.own } : null} onUse={async (services, own) => {
              if (await replay({ services, own, roster: state.roster })) go(services[0].name);
            }} />
          ) : service && result ? (
            <ServiceView key={service.name + (state.own ? "-own" : "")} service={service} result={result} board={board}
              own={state.own} model={model} busy={busy} shipped={shipped.find((s) => s.name === service.name)?.terraform}
              onChange={(terraform) => change((all) => ({
                ...all, services: all.services.map((s) => (s.name === service.name ? { ...s, terraform } : s)),
              }))} />
          ) : (
            <BoardView key={undone} board={board} state={state} busy={busy}
              source={state.own ? "own" : sameServices(state.services, shipped) ? "sample" : "edited"}
              onChange={change} onError={setError} />
          )}
      </main>
      <footer>All services, incidents and numbers in the sample are invented. Your edits stay in this browser tab.</footer>
    </>
  );
}
