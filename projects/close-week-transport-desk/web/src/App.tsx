import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { Detail } from "./Detail";
import { List, Own } from "./Extras";
import { changes } from "./logic";
import type { Desk, Move, Review } from "./types";
import { Week } from "./Week";

const KEY = "close-week-transport-desk-1";
interface Change { what: string; items: string[]; before: Desk }

function load(): Desk | null {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return Array.isArray(v?.queue) && Array.isArray(v?.team) && v.calendar ? v : null;
  } catch { return null; }
}
function store(desk: Desk) {
  try { localStorage.setItem(KEY, JSON.stringify(desk)); } catch { /* private mode: the page still works, it only forgets */ }
}
function useHash() {
  const [hash, set] = useState(location.hash);
  useEffect(() => {
    const on = () => { set(location.hash); window.scrollTo(0, 0); };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return hash;
}

export function App() {
  const hash = useHash();
  const [state, setState] = useState<{ desk: Desk; review: Review } | null>(null);
  const [change, setChange] = useState<Change | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const latest = useRef(state);
  latest.current = state;

  const start = useCallback(async () => {
    setFailed(null);
    try {
      let desk = load();
      let review: Review | null = null;
      if (desk) {
        try { review = await call<Review>("/api/review", desk); } catch (e) {
          if (!(e instanceof ApiError && e.refused)) throw e; // a server that is only down must not cost the visitor their queue
        }
      }
      if (!desk || !review) {
        desk = await call<Desk>("/api/sample");
        review = await call<Review>("/api/review", desk);
      }
      setState({ desk, review });
    } catch (e) { setFailed((e as Error).message); }
  }, []);
  useEffect(() => { void start(); }, [start]);
  useEffect(() => { if (state) store(state.desk); }, [state]);

  /** Resolves to a message when the server refuses the change; the week then stays as it was. */
  const commit = useCallback(async (desk: Desk, what: string): Promise<string | null> => {
    const mine = ++turn.current;
    setBusy(true); setNotice(null);
    try {
      const review = await call<Review>("/api/review", desk);
      if (mine !== turn.current) return null;
      const old = latest.current;
      if (old) setChange({ what, before: old.desk, items: changes(old.review, review, desk) });
      setState({ desk, review });
      return null;
    } catch (e) {
      return (e as Error).message;
    } finally { if (mine === turn.current) setBusy(false); }
  }, []);
  const act = async (desk: Desk | Promise<Desk>, what: string) => {
    setBusy(true);
    try { setNotice(await commit(await desk, what)); } catch (e) { setNotice((e as Error).message); setBusy(false); }
  };

  if (failed) return <main><h1>Close Week Transport Desk</h1><p className="error" role="alert">{failed}</p><button onClick={start}>Try again</button></main>;
  if (!state) return <main><h1>Close Week Transport Desk</h1><p>Planning the imports…</p></main>;

  const { desk, review } = state;
  const run = ({ kind, id, relief, text }: Move) => void act(call<Desk>("/api/move", { desk, move: { kind, id, relief } }), text);
  const props = { desk, review, busy, commit, run };
  const id = hash.match(/^#\/t\/(.+)$/)?.[1];
  const tabs = [["#/", "This week"], ["#/list", "Import list"], ["#/own", "Your own queue"]];
  let page = <Week {...props} />;
  if (hash === "#/list") page = <List review={review} />;
  else if (hash === "#/own") page = <Own desk={desk} busy={busy} commit={commit} />;
  else if (id) {
    let name = id;
    try { name = decodeURIComponent(id); } catch { /* a mistyped address ends at "not in the queue" */ }
    page = <Detail key={name} id={name} {...props} />;
  }

  return (
    <>
      <nav>
        <a className="brand" href="#/">Close Week Transport Desk</a>
        {tabs.map(([to, text]) => <a key={to} href={to} aria-current={(hash || "#/") === to ? "page" : undefined}>{text}</a>)}
        <button disabled={busy} onClick={() => void act(call<Desk>("/api/sample"), "Sample data reset")}>Reset sample data</button>
      </nav>
      <main>
        {notice && <p className="error" role="alert">{notice}</p>}
        {change && <div className="change" role="status">
          <div><b>{change.what}.</b> {change.items.length ? <ul>{change.items.map((t) => <li key={t}>{t}</li>)}</ul> : "No decision changed."}</div>
          <button disabled={busy} onClick={() => void act(change.before, "Undone")}>{change.what === "Undone" ? "Redo" : "Undo"}</button>
          <button aria-label="Close this message" onClick={() => setChange(null)}>✕</button>
        </div>}
        {page}
      </main>
      <footer>The health plan, its team, transports and costs are invented. Your changes stay in this browser.</footer>
    </>
  );
}
