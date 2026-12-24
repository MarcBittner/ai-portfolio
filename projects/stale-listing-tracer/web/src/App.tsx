import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { compare, investigate } from "./api";
import ChangeView from "./ChangeView";
import HomeView from "./HomeView";
import LogView from "./LogView";
import type { Action, Comparison, Investigation } from "./types";
import { FRESH, homes, restore, type Saved, span, type Tab, tabOf } from "./view";

const KEY = "stale-listing-tracer";
const TARGETS = [60, 120, 300, 600, 1800];
const TABS: [Tab, string][] = [["homes", "Wrong homes"], ["change", "Stop it happening again"], ["log", "Use your own log"]];

function stored(): Saved {
  let saved = FRESH;
  try { saved = restore(sessionStorage.getItem(KEY)); } catch { /* storage is off: start fresh */ }
  return { ...saved, tab: tabOf(location.hash) ?? saved.tab };
}

export default function App() {
  const [saved, setSaved] = useState<Saved>(stored);
  const [answer, setAnswer] = useState<{ log: string | null; data: Investigation } | null>(null);
  const [advice, setAdvice] = useState<{ log: string | null; target: number; data: Comparison } | null>(null);
  const [comparing, setComparing] = useState(false);
  const [draft, setDraft] = useState(saved.log ?? "");
  const [error, setError] = useState("");
  const [compareError, setCompareError] = useState("");
  const [busy, setBusy] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const lastAct = useRef(0);
  const { log, actions, target, tab, settings } = saved;
  // An answer to another log must not be shown under this one.
  const data = answer?.log === log ? answer.data : null;
  const comparison = advice?.log === log ? advice : null;
  const update = useCallback((part: Partial<Saved>) => setSaved((s) => ({ ...s, ...part })), []);
  const open = (next: Tab) => {
    if (next !== tab) history.pushState(null, "", `#${next}`);
    update({ tab: next });
  };

  useEffect(() => {
    const back = () => update({ tab: tabOf(location.hash) ?? "homes" });
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, [update]);

  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* storage full or off: a reload starts fresh */ }
  }, [saved]);

  useEffect(() => {
    const stop = new AbortController();
    setBusy(true);
    investigate(log, actions, target, stop.signal).then((d) => { setAnswer({ log, data: d }); setError(""); setBusy(false); }).catch((e) => {
      if (stop.signal.aborted) return;
      setError(e.message);
      setBusy(false);
    });
    return () => stop.abort();
  }, [log, actions, target, attempt]);

  useEffect(() => {
    if (tab !== "change") return;
    const stop = new AbortController();
    setComparing(true);
    const wait = setTimeout(() => compare(log, target, settings, stop.signal)
      .then((c) => { setAdvice({ log, target, data: c }); setCompareError(""); setComparing(false); })
      .catch((e) => { if (!stop.signal.aborted) { setAdvice(null); setCompareError(e.message); setComparing(false); } }), 250);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [log, target, settings, tab, attempt]);

  const wrong = useMemo(() => data?.homes.filter((h) => h.verdict === "wrong") ?? [], [data]);
  const unclear = data?.homes.filter((h) => h.verdict === "conflict").length ?? 0;
  const gone = wrong.filter((h) => h.gone).length;
  const act = (a: Action, home: string) => {
    // A double tap is one repair, even when the first answer is back before the second tap.
    if (Date.now() - lastAct.current < 500) return;
    lastAct.current = Date.now();
    update({ actions: [...actions, a], selected: home });
  };
  const reset = () => { setError(""); setCompareError(""); setAttempt((n) => n + 1); setDraft(""); open("homes"); setSaved(FRESH); };
  const traceLog = (text: string | null) => update({ log: text, actions: [], selected: null });

  return (
    <>
      <header>
        <div className="bar">
          <strong className="name">Stale listing tracer</strong>
          <label>Every screen right within{" "}
            <select value={target} onChange={(e) => update({ target: Number(e.target.value) })}>
              {TARGETS.map((t) => <option key={t} value={t}>{t / 60} min</option>)}
            </select>
          </label>
          <button onClick={reset}>Reset sample data</button>
        </div>
        <h1>{!data ? (error ? (log === null ? "No answer yet" : "This log could not be traced") : "Reading the log") : wrong.length
          ? <>{wrong.length} of {homes(data.homes.length)} show something out of date.
              {gone > 0 && <> {gone} still {gone === 1 ? "says" : "say"} For sale and {gone === 1 ? "is" : "are"} not.</>}</>
          : <>No home is late. {homes(data.homes.length)} checked.
              {unclear > 0 && <> {unclear} {unclear === 1 ? "needs" : "need"} an answer from the feed.</>}</>}</h1>
        <p className="purpose">For the engineer on call at a listing site: find the step that lost an update, repair the home,
          then choose the code change that stops it.</p>
        <p className="sub">{log === null ? "One invented hour" : "Your log"}
          {data && <>: {data.log_lines} log lines up to {data.end} UTC.</>}</p>
        <nav aria-label="Views">
          {TABS.map(([id, label]) =>
            <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => open(id)}>{label}</button>)}
        </nav>
      </header>
      <main>
        {error && (
          <div className="alert" role="alert">
            <span>{error}</span>
            {actions.length > 0 && <button onClick={() => update({ actions: actions.slice(0, -1) })}>Undo last repair</button>}
            <button onClick={() => setAttempt((n) => n + 1)}>Try again</button>
            {log !== null && !data && <button onClick={() => traceLog(null)}>Back to the sample</button>}
          </div>
        )}
        {tab === "homes" && data && (
          <HomeView data={data} busy={busy} selected={saved.selected} act={act} canUndo={actions.length > 0}
            select={(home) => update({ selected: home })} undo={() => update({ actions: actions.slice(0, -1) })}
            next={() => open("change")} />
        )}
        {tab === "change" && (comparison || !error) && (
          <ChangeView data={comparison?.data ?? null} busy={comparing} error={error ? "" : compareError} settings={settings} target={comparison?.target ?? target}
            repaired={actions.length > 0} retry={() => setAttempt((n) => n + 1)}
            addresses={Object.fromEntries(data?.homes.map((h) => [h.home, h.address ?? h.home]) ?? [])}
            total={data?.homes.length ?? 0} change={(s) => update({ settings: s })} />
        )}
        {tab === "log" && (
          <LogView own={log} text={draft} setText={setDraft} data={data} error={error} busy={busy}
            use={traceLog} show={() => open("homes")} />
        )}
      </main>
    </>
  );
}
