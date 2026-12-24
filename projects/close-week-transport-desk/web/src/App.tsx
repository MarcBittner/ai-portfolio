import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { Detail } from "./Detail";
import { List, Own } from "./Extras";
import { changes } from "./logic";
import type { Desk, Move, Review } from "./types";
import { type Commit, Week } from "./Week";

const KEY = "close-week-transport-desk-1";
interface Change { what: string; items: string[]; before: Desk; at: string }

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
  const latest = useRef(state);
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const waiting = useRef(0);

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
      setState((latest.current = { desk, review }));
    } catch (e) { setFailed((e as Error).message); }
  }, []);
  useEffect(() => { void start(); }, [start]);
  useEffect(() => { if (state) store(state.desk); }, [state]);

  /** Changes wait in line, and each starts from the week the one before it left, so quick edits do not undo each other.
   *  Resolves to a message when the server refuses the change; the week then stays as it was. */
  const commit = useCallback<Commit>((edit, what) => {
    waiting.current++;
    setBusy(true);
    const done = line.current.then(async () => {
      setNotice(null);
      try {
        const old = latest.current!;
        const desk = await edit(old.desk);
        const review = await call<Review>("/api/review", desk);
        setChange({ what, before: old.desk, items: changes(old.review, review, desk), at: location.hash });
        setState((latest.current = { desk, review }));
        return null;
      } catch (e) {
        return (e as Error).message;
      } finally { if (--waiting.current === 0) setBusy(false); }
    });
    line.current = done;
    return done;
  }, []);
  /** For buttons: the answer appears at the top of the page, so go there. */
  const act = async (edit: Parameters<Commit>[0], what: string) => {
    setNotice(await commit(edit, what));
    window.scrollTo(0, 0);
  };

  if (failed) return <main><h1>Close Week Transport Desk</h1><p className="error" role="alert">{failed}</p><button onClick={start}>Try again</button></main>;
  if (!state) return <main><h1>Close Week Transport Desk</h1><p>Planning the imports…</p></main>;

  const { desk, review } = state;
  const run = ({ kind, id, relief, text }: Move) => void act((now) => call<Desk>("/api/move", { desk: now, move: { kind, id, relief } }), text);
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
        <button disabled={busy} onClick={() => void act(() => call<Desk>("/api/sample"), "Sample data reset")}>Reset sample data</button>
      </nav>
      <main>
        {notice && <p className="error" role="alert">{notice}</p>}
        {change && (!["#/list", "#/own"].includes(hash) || change.at === hash) && <div className="change" role="status">
          <div><b>{change.what}.</b> {change.items.length ? <ul>{change.items.map((t) => <li key={t}>{t}</li>)}</ul> : "No decision changed."}</div>
          <button disabled={busy} onClick={() => void act(() => change.before, "Undone")}>{change.what === "Undone" ? "Redo" : "Undo"}</button>
          <button aria-label="Close this message" onClick={() => setChange(null)}>✕</button>
        </div>}
        {page}
      </main>
      <footer>The sample health plan, its team, transports and costs are invented. Your changes are saved in this browser only.</footer>
    </>
  );
}
