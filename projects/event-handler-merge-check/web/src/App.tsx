import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { Home } from "./Home";
import { RepairPage, ReplayPage } from "./Pages";
import type { Desk, Input, Offer, Report } from "./types";

const KEY = "event-handler-merge-check-1";

interface Saved { input: Input; taken: string[] }
function load(): Saved | null {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return ["source", "schema", "events"].every((k) => typeof v?.input?.[k] === "string") && Array.isArray(v.taken) ? v : null;
  } catch { return null; }
}
function store(s: Saved) {
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* private mode: the page works, it only forgets */ }
}

export function App() {
  const [hash, setHash] = useState(location.hash);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [change, setChange] = useState<{ what: string; before: Desk } | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const on = () => { setHash(location.hash); setFailed(null); window.scrollTo(0, 0); };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  useEffect(() => {
    document.title = `${hash.startsWith("#/replay/") ? "Replay" : hash === "#/repair" ? "Next repair" : "Trials"} | Event Handler Merge Check`;
  }, [hash]);

  const put = (d: Desk) => { setDesk(d); store(d); };
  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    setFailed(null);
    try { await work(); } catch (e) { setFailed((e as Error).message); window.scrollTo(0, 0); } finally { setBusy(false); }
  };
  const fresh = async (): Promise<Desk> => {
    const input = await call<Input>("/api/sample");
    return { input, report: await call<Report>("/api/check", input), taken: [] };
  };
  const start = useCallback(() => run(async () => {
    const saved = load();
    if (saved) try {
      put({ ...saved, report: await call<Report>("/api/check", saved.input) });
      return;
    } catch (e) { if (!(e as { refused?: boolean }).refused) throw e; }
    put(await fresh());
  }), []);
  useEffect(() => { void start(); }, [start]);

  if (!desk) return <main><h1>Can this AI-written Kafka handler be merged?</h1>{failed ? <><p className="error" role="alert">{failed}</p><button onClick={start}>Try again</button></> : <p>Running the handler through its trials…</p>}</main>;

  const check = (input: Input) => run(async () => {
    const report = await call<Report>("/api/check", input);
    setChange({ what: "Your text has been checked.", before: desk });
    put({ input, report, taken: [] });
    window.scrollTo(0, 0);
  });
  const take = (o: Offer) => {
    const settled = o.after!.rows.filter((r, i) => r.wrong === 0 && o.before.rows[i].wrong > 0).map((r) => r.name);
    setChange({ what: `Repair taken. Settled: ${settled.join("; ")}.`, before: desk });
    put({ input: { ...desk.input, source: o.source!, schema: o.schema! }, report: o.after!, taken: [...desk.taken, o.title!] });
    location.hash = "#/";
  };
  const reset = () => run(async () => { put(await fresh()); setChange(null); location.hash = "#/"; });
  const trial = hash.match(/^#\/replay\/([\w:]+)$/)?.[1];

  return (
    <>
      <nav>
        <a className="brand" href="#/">Event Handler Merge Check</a>
        <a href="#/" aria-current={!trial && hash !== "#/repair" ? "page" : undefined}>Trials</a>
        <a href="#/repair" aria-current={hash === "#/repair" ? "page" : undefined}>Next repair</a>
        <button disabled={busy} onClick={reset}>Reset sample data</button>
      </nav>
      <main>
        {failed && <p className="error" role="alert">{failed}</p>}
        {busy && <p className="note" role="status">Running the trials…</p>}
        {change && !trial && hash !== "#/repair" && <div className="change" role="status"><div>{change.what}</div>
          <button disabled={busy} onClick={() => { put(change.before); setChange(null); }}>Undo</button>
          <button aria-label="Close this message" onClick={() => setChange(null)}>✕</button></div>}
        {trial ? <ReplayPage desk={desk} trial={trial} /> : hash === "#/repair" ? <RepairPage desk={desk} take={take} busy={busy} /> : <Home desk={desk} busy={busy} check={check} />}
      </main>
      <footer>The shop, its stock and its orders are invented. Your text is stored in this browser only. The server runs it and keeps no copy. If a language model is connected, Show the next repair sends it your code.</footer>
    </>
  );
}
