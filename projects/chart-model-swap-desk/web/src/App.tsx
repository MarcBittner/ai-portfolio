import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { Own, ReleaseNote } from "./Extras";
import { changes } from "./logic";
import { Read } from "./Read";
import { Swap } from "./Swap";
import type { Desk, Review } from "./types";
import { type Commit, once } from "./ui";

const KEY = "chart-model-swap-desk-1";
interface Change { what: string; items: string[]; before: Desk; at: string }

function load(): Desk | null {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return Array.isArray(v?.questions) && v.settings ? v : null;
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
          if (!(e instanceof ApiError && e.refused)) throw e; // a server that is only down must not cost the visitor their answers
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

  /** Changes wait in line, and each starts from the desk the one before it left, so quick edits do not undo each other.
   *  Resolves to a message when the server refuses the change; the desk then stays as it was. */
  const commit = useCallback<Commit>((edit, what, showOn) => {
    waiting.current++;
    setBusy(true);
    const done = line.current.then(async () => {
      setNotice(null);
      try {
        const old = latest.current!;
        const desk = await edit(old.desk);
        const review = await call<Review>("/api/review", desk);
        setChange({ what, before: old.desk, items: changes(old.review, review, desk), at: showOn ?? (location.hash || "#/") });
        setState((latest.current = { desk, review }));
        return null;
      } catch (e) {
        return (e as Error).message;
      } finally { if (--waiting.current === 0) setBusy(false); }
    });
    line.current = done;
    return done;
  }, []);
  /** For controls without a place of their own for a refusal: it is shown at the top of the page, so go there. */
  const run = async (edit: Parameters<Commit>[0], what: string) => {
    const refused = await commit(edit, what);
    setNotice(refused);
    if (refused) window.scrollTo(0, 0);
  };
  const act = async (edit: Parameters<Commit>[0], what: string) => { await run(edit, what); window.scrollTo(0, 0); };

  useEffect(() => {
    const title = hash.startsWith("#/q/") ? "Read a chart" : hash === "#/note" ? "Release note" : hash === "#/own" ? "Your own answers" : "The swap";
    document.title = `${title} | Chart Model Swap Desk`;
  }, [hash]);

  if (failed) return <main><h1>Chart Model Swap Desk</h1><p className="error" role="alert">{failed}</p><button onClick={start}>Try again</button></main>;
  if (!state) return <main><h1>Chart Model Swap Desk</h1><p>Comparing the answers…</p></main>;

  const { desk, review } = state;
  const props = { desk, review, busy, commit, run };
  const id = hash.match(/^#\/q\/(.+)$/)?.[1];
  const tabs = [["#/", "The swap"], ["#/note", "Release note"], ["#/own", "Your own answers"]];
  let page = <Swap {...props} />;
  if (hash === "#/note") page = <ReleaseNote review={review} />;
  else if (hash === "#/own") page = <Own busy={busy} commit={commit} />;
  else if (id) page = <Read key={id} id={id} {...props} />;

  return (
    <>
      <nav>
        <a className="brand" href="#/">Chart Model Swap Desk</a>
        {tabs.map(([to, text]) => <a key={to} href={to} aria-current={(hash || "#/") === to ? "page" : undefined}>{text}</a>)}
        <button disabled={busy} onClick={() => void act(() => call<Desk>("/api/sample"), "Sample data reset")}>Reset sample data</button>
      </nav>
      <main>
        {notice && <p className="error" role="alert">{notice}</p>}
        {change && change.at === (hash || "#/") && <div className="change" role="status">
          <div><b>{change.what}.</b> {change.items.length > 0 && <ul>{change.items.map((t) => <li key={t}>{t}</li>)}</ul>}</div>
          <button disabled={busy} onClick={once(() => void act(() => change.before, change.what === "Undone" ? "Done again" : "Undone"))}>{change.what === "Undone" ? "Redo" : "Undo"}</button>
          <button aria-label="Close this message" onClick={() => setChange(null)}>✕</button>
        </div>}
        {page}
      </main>
      <footer>The charts, models, answers and prices of the sample are invented. Your answers are saved in this browser only.</footer>
    </>
  );
}
