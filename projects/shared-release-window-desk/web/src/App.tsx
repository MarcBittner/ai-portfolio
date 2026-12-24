import { useCallback, useEffect, useRef, useState } from "react";
import { assess, getSample } from "./api";
import { Plan } from "./Plan";
import { Queue } from "./Queue";
import { Run } from "./Run";
import type { Answer, Cluster, Space } from "./types";
import { at, breaks, verdict } from "./view";

type Tab = "queue" | "plan" | "live";
const KEY = "release-window";

function stored(): Space | null {
  try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null"); } catch { return null; }
}

export function App() {
  const [space, setSpace] = useState<Space | null>(null);
  const [checked, setChecked] = useState<{ space: Space; answer: Answer } | null>(null);
  const [tab, setTab] = useState<Tab>("queue");
  const [selected, setSelected] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const turn = useRef(0);

  const change = useCallback((next: Space) => {
    setSpace(next);
    try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* private mode: the page still works */ }
  }, []);
  const reset = useCallback(async () => {
    try {
      const sample = await getSample();
      change(sample);
      setSelected(sample.changes[0].id);
      setTab("queue");
      setRunning(false);
    } catch (e) { setError((e as Error).message); }
  }, [change]);
  const check = useCallback(async (next: Space) => {
    const mine = ++turn.current;
    try {
      const answer = await assess(next);
      if (mine === turn.current) { setChecked({ space: next, answer }); setError(""); }
    } catch (e) { if (mine === turn.current) setError((e as Error).message); }
  }, []);

  useEffect(() => { const old = stored(); if (old) setSpace(old); else void reset(); }, [reset]);
  useEffect(() => {
    if (!space) return;
    const wait = setTimeout(() => void check(space), checked ? 250 : 0);
    return () => clearTimeout(wait);
  }, [space, check]);

  if (!space) return <main><p>{error || "Loading the window…"}</p>{error && <button onClick={reset}>Try again</button>}</main>;
  const { window: w } = space;
  const answer = checked?.answer;
  const stale = checked?.space !== space;
  const first = answer?.queue.find((s) => breaks(s).length);
  const setWindow = (part: Partial<Space["window"]>) => change({ ...space, window: { ...w, ...part } });

  return (
    <main>
      <header>
        <div><h1>Shared release window</h1><p>Every team's change for tonight, checked against the others.</p></div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      {error && <p role="alert" className="alert">{error} {stale && "What you see below is the last answer. "}
        <button onClick={() => check(space)}>Try again</button></p>}

      {running && checked ? <Run space={checked.space} first={checked.answer} close={() => setRunning(false)} /> : (
        <>
          {answer && (
            <div className={`verdict ${answer.queue_breaks ? "break" : "ok"}`}>
              <div>
                <p className="big">{verdict(checked!.space, answer.queue_breaks)}</p>
                {first && <p>First, step {answer.queue.indexOf(first) + 1}: {breaks(first)[0].title}.</p>}
              </div>
              {tab !== "plan" && <button className="main" onClick={() => setTab("plan")}>Show the safe plan</button>}
            </div>
          )}
          <div className="controls">
            <label>Opens <input type="time" value={w.start} onChange={(e) => e.target.value && setWindow({ start: e.target.value })} /></label>
            <Minutes value={w.minutes} save={(minutes) => setWindow({ minutes })} />
            <span className="closes">closes {at(w.start, w.minutes)}</span>
            <label>Engineers{" "}
              <select value={w.engineers} onChange={(e) => setWindow({ engineers: Number(e.target.value) })}>
                {[1, 2, 3, 4, 5, 6].map((n) => <option key={n}>{n}</option>)}
              </select>
            </label>
            <label><input type="checkbox" checked={w.keep_way_back} onChange={(e) => setWindow({ keep_way_back: e.target.checked })} />
              Keep a way back for every release</label>
          </div>
          <nav>
            {([["queue", "As queued"], ["plan", "Safe plan"], ["live", "Live clusters"]] as [Tab, string][]).map(([key, text]) => (
              <button key={key} aria-pressed={tab === key} onClick={() => setTab(key)}>{text}</button>
            ))}
            <span className="state" role="status">{stale && !error ? "Checking…" : ""}</span>
          </nav>
          {tab === "live" ? <Live space={space} change={change} /> : answer && (tab === "queue"
            ? <Queue space={space} answer={answer} selected={selected || space.changes[0]?.id} select={setSelected} change={change} />
            : <Plan space={checked!.space} answer={answer} begin={() => setRunning(true)} />)}
        </>
      )}
      <footer>Teams, clusters and changes are invented. Text you paste is checked in memory and not kept on the server.</footer>
    </main>
  );
}

function Minutes({ value, save }: { value: number; save: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const number = Number(text);
  const good = Number.isInteger(number) && number >= 10 && number <= 720;
  return (
    <label>Window minutes <input type="number" min={10} max={720} step={5} value={text} aria-invalid={!good}
      onChange={(e) => {
        setText(e.target.value);
        const n = Number(e.target.value);
        if (Number.isInteger(n) && n >= 10 && n <= 720) save(n);
      }} />{!good && <small className="break"> 10 to 720</small>}</label>
  );
}

function Live({ space, change }: { space: Space; change: (s: Space) => void }) {
  const [name, setName] = useState(space.clusters[0].name);
  const cluster = space.clusters.find((c) => c.name === name) ?? space.clusters[0];
  const [draft, setDraft] = useState<Cluster>(cluster);
  useEffect(() => setDraft(cluster), [cluster]);
  return (
    <section className="live">
      <p>What runs now. Paste the output of <code>kubectl get nodes,deployments,poddisruptionbudgets,hpa -A -o yaml</code> for a cluster.</p>
      <div className="controls">
        <label>Cluster{" "}
          <select value={cluster.name} onChange={(e) => setName(e.target.value)}>
            {space.clusters.map((c) => <option key={c.name}>{c.name}</option>)}
          </select>
        </label>
        <label>Control plane version <input value={draft.version} size={6} maxLength={20}
          onChange={(e) => setDraft({ ...draft, version: e.target.value })} /></label>
      </div>
      <textarea aria-label={`Live state of ${cluster.name}`} spellCheck={false} rows={24} value={draft.live} maxLength={200_000}
        onChange={(e) => setDraft({ ...draft, live: e.target.value })} />
      <div className="bar">
        <button className="main" disabled={draft.live === cluster.live && draft.version === cluster.version}
          onClick={() => change({ ...space, clusters: space.clusters.map((c) => (c.name === cluster.name ? draft : c)) })}>
          Check against this state</button>
        <button onClick={() => setDraft(cluster)}>Undo edits</button>
      </div>
    </section>
  );
}
