import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { Claim, firstDraft, type Draft } from "./Claim";
import { Detail } from "./Detail";
import { Memo, Table } from "./Extras";
import { changes } from "./logic";
import { Quarter } from "./Quarter";
import type { Desk, Review, Sample } from "./types";

const KEY = "ai-pilot-margin-desk-1";
const body = ({ economics, limits, pilots }: Desk): Desk => ({ economics, limits, pilots });
interface Change { what: string; items: string[]; before: Desk }

function load(): { desk: Desk; draft: Draft } | null {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return v?.desk?.pilots && typeof v?.draft?.text === "string" && v.draft.form ? v : null;
  } catch { return null; }
}
function store(desk: Desk, draft: Draft) {
  try { localStorage.setItem(KEY, JSON.stringify({ desk, draft })); } catch { /* private mode: the page still works, it only forgets */ }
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
  const [sample, setSample] = useState<Sample | null>(null);
  const [state, setState] = useState<{ desk: Desk; review: Review } | null>(null);
  const [draft, setDraftState] = useState<Draft | null>(null);
  const [change, setChange] = useState<Change | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const latest = useRef(state);
  latest.current = state;

  const start = useCallback(async () => {
    setFailed(null);
    try {
      const s = await call<Sample>("/api/sample");
      const kept = load();
      let desk = kept?.desk ?? body(s), d = kept?.draft ?? firstDraft(s), review: Review;
      try { review = await call<Review>("/api/review", body(desk)); } catch (e) {
        if (!kept || !(e instanceof ApiError && e.refused)) throw e; // a server that is only down must not cost the visitor their numbers
        desk = body(s); d = firstDraft(s);
        review = await call<Review>("/api/review", desk);
      }
      setSample(s); setDraftState(d); setState({ desk, review });
    } catch (e) { setFailed((e as Error).message); }
  }, []);
  useEffect(() => { void start(); }, [start]);
  useEffect(() => { if (state && draft) store(state.desk, draft); }, [state, draft]);

  /** Resolves to a message when the server refuses the change; the desk then stays as it was. */
  const commit = useCallback(async (desk: Desk, what: string): Promise<string | null> => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const review = await call<Review>("/api/review", body(desk));
      if (mine !== turn.current) return null;
      const old = latest.current;
      if (old) {
        const names = Object.fromEntries([...old.desk.pilots, ...desk.pilots].map((p) => [p.id, p.name]));
        setChange({ what, before: old.desk, items: changes(old.review, review, names) });
      }
      setState({ desk, review });
      return null;
    } catch (e) {
      return e instanceof ApiError ? e.message : "The change could not be counted.";
    } finally { if (mine === turn.current) setBusy(false); }
  }, []);

  if (failed) return <main><h1>AI Pilot Margin Desk</h1><p className="error" role="alert">{failed}</p><button onClick={start}>Try again</button></main>;
  if (!sample || !state || !draft) return <main><h1>AI Pilot Margin Desk</h1><p>Counting the pilots…</p></main>;

  const { desk, review } = state;
  const waiting = !(draft.id && desk.pilots.some((p) => p.id === draft.id)) && draft.text.startsWith(sample.note.note.slice(0, 20));
  const id = hash.match(/^#\/pilot\/(.+)$/)?.[1];
  const pilot = desk.pilots.find((p) => p.id === id), row = review.pilots.find((p) => p.id === id);
  const tabs = [["#/", "This quarter"], ["#/claim", waiting ? "New claim (1)" : "New claim"], ["#/memo", "Memo"], ["#/table", "Your own pilots"]];

  let page = <Quarter desk={desk} review={review} waiting={waiting} commit={commit} />;
  if (hash === "#/claim") page = <Claim {...{ sample, desk, review, draft, busy, commit }} setDraft={setDraftState} />;
  else if (hash === "#/memo") page = <Memo review={review} />;
  else if (hash === "#/table") page = <Table desk={desk} busy={busy} commit={commit} />;
  else if (id) page = pilot && row ? <Detail key={id} {...{ pilot, row, desk, review, busy, commit }} />
    : <><h1>This pilot is not in the review</h1><p>It was removed, or the sample was reset. <a href="#/">Back to the quarter</a></p></>;

  return (
    <>
      <nav>
        <a className="brand" href="#/">AI Pilot Margin Desk</a>
        {tabs.map(([to, text]) => <a key={to} href={to} aria-current={(hash || "#/") === to ? "page" : undefined}>{text}</a>)}
        <button disabled={busy} onClick={async () => {
          const problem = await commit(body(sample), "Sample data reset");
          if (problem) setFailed(problem); else setDraftState(firstDraft(sample));
        }}>Reset sample data</button>
      </nav>
      <main>
        {change && <div className="change" role="status">
          <div><b>{change.what}.</b> {change.items.length ? <ul>{change.items.map((t) => <li key={t}>{t}</li>)}</ul> : "No decision changed."}</div>
          <button disabled={busy} onClick={async () => { const problem = await commit(change.before, "Undone"); if (problem) setFailed(problem); }}>{change.what === "Undone" ? "Redo" : "Undo"}</button>
          <button aria-label="Close this message" onClick={() => setChange(null)}>✕</button>
        </div>}
        {page}
      </main>
      <footer>The brand, its teams, pilots and numbers are invented. Your changes stay in this browser.</footer>
    </>
  );
}
