import { useCallback, useEffect, useMemo, useState } from "react";
import { compare, investigate } from "./api";
import ChangeView from "./ChangeView";
import HomeView from "./HomeView";
import LogView from "./LogView";
import type { Action, Comparison, Investigation } from "./types";
import { FRESH, homes, restore, type Saved, span, type Tab } from "./view";

const KEY = "stale-listing-tracer";
const TARGETS = [60, 120, 300, 600, 1800];
const TABS: [Tab, string][] = [["homes", "Wrong homes"], ["change", "Stop it happening again"], ["log", "Use your own log"]];

function stored(): Saved {
  try { return restore(sessionStorage.getItem(KEY)); } catch { return FRESH; }
}

export default function App() {
  const [saved, setSaved] = useState<Saved>(stored);
  const [data, setData] = useState<Investigation | null>(null);
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [error, setError] = useState("");
  const [compareError, setCompareError] = useState("");
  const [busy, setBusy] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const { log, actions, target, tab, settings } = saved;
  const update = useCallback((part: Partial<Saved>) => setSaved((s) => ({ ...s, ...part })), []);

  useEffect(() => {
    try { sessionStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* storage full or off: a reload starts fresh */ }
  }, [saved]);

  useEffect(() => {
    const stop = new AbortController();
    setBusy(true);
    investigate(log, actions, target, stop.signal).then((d) => { setData(d); setError(""); setBusy(false); }).catch((e) => {
      if (stop.signal.aborted) return;
      setError(e.message);
      setBusy(false);
    });
    return () => stop.abort();
  }, [log, actions, target, attempt]);

  useEffect(() => {
    if (tab !== "change") return;
    const stop = new AbortController();
    const wait = setTimeout(() => compare(log, target, settings, stop.signal)
      .then((c) => { setComparison(c); setCompareError(""); })
      .catch((e) => { if (!stop.signal.aborted) { setComparison(null); setCompareError(e.message); } }), 250);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [log, target, settings, tab, attempt]);

  const wrong = useMemo(() => data?.homes.filter((h) => h.verdict === "wrong") ?? [], [data]);
  const gone = wrong.filter((h) => h.gone).length;
  const act = (a: Action, home: string) => update({ actions: [...actions, a], selected: home });
  const reset = () => { setError(""); setCompareError(""); setAttempt((n) => n + 1); setSaved(FRESH); };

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
        <h1>{!data ? "Reading the log" : wrong.length
          ? <>{wrong.length} of {homes(data.homes.length)} show buyers something out of date.
              {gone > 0 && <> {gone} still {gone === 1 ? "says" : "say"} For sale and {gone === 1 ? "is" : "are"} not.</>}</>
          : <>All {homes(data.homes.length)} are up to date, on time or waiting for the feed.</>}</h1>
        <p className="sub">{log === null ? "One invented hour of listing updates" : "Your log"}
          {data && <>, {data.log_lines} log lines, read at {data.end} UTC. Late means wrong for more than {span(target)}.</>}</p>
        <nav aria-label="Views">
          {TABS.map(([id, label]) =>
            <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => update({ tab: id })}>{label}</button>)}
        </nav>
      </header>
      <main>
        {error && (
          <div className="alert" role="alert">
            <span>{error}</span>
            {actions.length > 0 && <button onClick={() => update({ actions: actions.slice(0, -1) })}>Undo last repair</button>}
            <button onClick={() => setAttempt((n) => n + 1)}>Try again</button>
          </div>
        )}
        {tab === "homes" && data && (
          <HomeView data={data} busy={busy} selected={saved.selected} act={act} canUndo={actions.length > 0}
            select={(home) => update({ selected: home })} undo={() => update({ actions: actions.slice(0, -1) })}
            next={() => update({ tab: "change" })} />
        )}
        {tab === "change" && (
          <ChangeView data={comparison} error={compareError} settings={settings} target={target}
            addresses={Object.fromEntries(data?.homes.map((h) => [h.home, h.address ?? h.home]) ?? [])}
            total={data?.homes.length ?? 0} change={(s) => update({ settings: s })} />
        )}
        {tab === "log" && (
          <LogView own={log} data={data} error={error} busy={busy}
            use={(text) => update({ log: text, actions: [], selected: null })} show={() => update({ tab: "homes" })} />
        )}
      </main>
    </>
  );
}
