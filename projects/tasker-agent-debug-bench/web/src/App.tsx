import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import Builds from "./Builds";
import Debug from "./Debug";
import OwnMemo from "./OwnMemo";
import Settings from "./Settings";
import type { Build, Case, ReaderKind, Released, RunResult, Sample } from "./types";
import { CHANGE_TEXT, newest, outcome } from "./view";

const STORE = "tasker-bench-1";
type Tab = "debug" | "settings" | "own" | "builds";
interface Saved { base: Build; draft: Build; cases: Case[]; history: (Released & { first?: boolean })[] }

const fresh = (s: Sample): Saved => ({ base: s.build, draft: s.build, cases: s.cases, history: [] });
const load = (): Saved | null => {
  try {
    return JSON.parse(localStorage.getItem(STORE) ?? "null");
  } catch {
    return null;
  }
};

export default function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [reader, setReader] = useState<ReaderKind>("rules");
  const [result, setResult] = useState<RunResult | null>(null);
  const [selected, setSelected] = useState("TM-101");
  const [tab, setTab] = useState<Tab>("debug");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const turn = useRef(0);
  const panel = useRef<HTMLDivElement>(null);

  const start = useCallback(() => {
    setError("");
    api.getSample().then((s) => {
      setSample(s);
      setSaved((now) => now ?? load() ?? fresh(s));
    }, (e) => { setError(e.message); setBusy(false); });
  }, []);
  useEffect(start, [start]);

  const run = useCallback(async () => {
    if (!saved) return;
    const mine = ++turn.current;
    setBusy(true);
    try {
      const r = await api.run({ base: saved.base, draft: saved.draft, cases: saved.cases, reader });
      if (mine !== turn.current) return;
      setResult(r);
      setError("");
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, [saved, reader]);
  useEffect(() => {
    if (!saved) return;
    try {
      localStorage.setItem(STORE, JSON.stringify(saved));
    } catch { /* A full or blocked store only costs the visitor the draft after a reload. */ }
    void run();
  }, [saved, run]);

  if (!sample || !saved || !result) {
    return <main className="wait">
      {error ? <><p role="alert">{error}</p>
        <button onClick={() => (saved ? void run() : start())}>Try again</button>
        <button onClick={() => { localStorage.removeItem(STORE); location.reload(); }}>Reset sample data</button></>
        : <p>Running the test memos</p>}
    </main>;
  }

  const { base, draft, cases, history } = saved;
  const update = (patch: Partial<Saved>) => setSaved({ ...saved, ...patch });
  const hasDraft = result.changes.length > 0;
  const nextVersion = () => newest([base.version, ...history.map((h) => h.build.version)]);
  const shown = result.draft;
  const present = cases.filter((c) => result.draft[c.id]);
  const wrong = present.filter((c) => shown[c.id].status === "wrong").length;
  const luck = present.filter((c) => shown[c.id].status === "luck").length;
  const current = present.find((c) => c.id === selected) ?? present[0];

  const open = (id: string) => {
    setSelected(id);
    setTab("debug");
    if (window.innerWidth < 900) panel.current?.scrollIntoView({ behavior: "smooth" });
  };
  const doRelease = async () => {
    setBusy(true);
    try {
      const out = await api.release({ base, draft, cases, reader }, nextVersion());
      const first = history.length ? history : [{ build: base, changelog: "", design: "", digest: "", first: true }];
      update({ base: out.build, draft: out.build, history: [out, ...first] });
      setTab("builds");
      setError("");
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };
  const reset = () => {
    setSaved(fresh(sample));
    setReader("rules");
    setSelected("TM-101");
    setTab("debug");
    setError("");
  };

  return <>
    <header className="top">
      <div>
        <p className="agent">Tasker intake agent, build {base.version}{hasDraft && " with an unreleased draft"}</p>
        <h1>{wrong ? `${wrong} of ${present.length} tasking memos go out with the wrong suspense, office or decision`
          : `All ${present.length} tasking memos end right`}</h1>
        <p className="sub">{luck > 0 && <b>{luck} more {luck === 1 ? "is" : "are"} right only by luck. </b>}
          Find the step that broke, not the step where it shows. Then prove the repair on every memo before release.</p>
      </div>
      <div className="controls">
        <label>Step 1 is read by
          <select value={reader} onChange={(e) => setReader(e.target.value as ReaderKind)}>
            <option value="rules">Rule-based reader</option>
            <option value="model">Live model</option>
          </select>
        </label>
        <button onClick={reset}>Reset sample data</button>
        <p className="by" data-testid="reader-note">{readerNote(result, reader, busy)}</p>
      </div>
    </header>

    {error && <p className="error" role="alert">{error} <button onClick={() => { setError(""); void run(); }}>Run again</button></p>}

    <main className="bench" aria-busy={busy}>
      <section className="left">
        <h2>Test memos</h2>
        <ul className="memos">
          {present.map((c) => {
            const r = shown[c.id];
            const cmp = result.compare[c.id];
            const tag = hasDraft && cmp.change !== "same" ? CHANGE_TEXT[cmp.change]
              : { right: "Right", wrong: "Wrong", luck: "Right by luck" }[r.status];
            const tone = hasDraft && cmp.change === "fixed" ? "good" : r.status === "right" ? "plain" : r.status === "luck" ? "warn" : "bad";
            const said = outcome(Object.fromEntries(Object.entries(r.steps).map(([k, v]) => [k, v.said])) as never);
            const right = outcome(c.expected);
            return <li key={c.id}>
              <button className={c.id === current.id && tab === "debug" ? "memo on" : "memo"} onClick={() => open(c.id)}>
                <span className="id">{c.id}</span>
                <b>{c.title}</b>
                <span className={`tag ${tone}`}>{tag}</span>
                {r.status === "wrong" && <small><s>{said}</s><br />Right: {right}</small>}
              </button>
            </li>;
          })}
        </ul>

        <h2>Release check{hasDraft ? "" : " (no draft yet)"}</h2>
        {hasDraft ? <ul className="changes">
          {result.changes.map((c) => <li key={c.step + c.what}><b>{c.what}</b>: <s>{c.from}</s> {c.to}</li>)}
        </ul> : <p className="hint">Try a repair or change a setting. The draft is run on all {present.length} memos at once.</p>}
        {hasDraft && <ul className="checks">
          {result.gate.checks.map((c) => <li key={c.rule} className={c.ok ? "ok" : "no"}>
            <span aria-label={c.ok ? "passed" : "failed"}>{c.ok ? "✓" : "✕"}</span>
            <span><b>{c.text}</b><small>{c.detail}</small></span></li>)}
        </ul>}
        {hasDraft && <div className="row">
          <button className="main" disabled={!result.gate.open || busy} onClick={doRelease}>
            {result.gate.open ? "Release this build" : "Release blocked"}</button>
          <button onClick={() => update({ draft: base })}>Discard draft</button>
        </div>}
      </section>

      <section className="right" ref={panel}>
        <nav>
          {([["debug", "Debug a memo"], ["settings", "Agent settings"], ["own", "Test your own memo"], ["builds", "Released builds"]] as const)
            .map(([id, label]) => <button key={id} aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</button>)}
        </nav>
        {tab === "debug" && <Debug key={current.id} memo={current} result={result} bench={{ base, draft, cases, reader }} sample={sample}
          hasDraft={hasDraft} onTry={(build) => update({ draft: { ...build, version: base.version } })} onOpen={open}
          onRemove={current.id.startsWith("MY-") ? () => update({ cases: cases.filter((c) => c.id !== current.id) }) : undefined} />}
        {tab === "settings" && <Settings key={JSON.stringify(draft.offices)} draft={draft} base={base} sample={sample} prompt={result.prompt}
          onChange={(b) => update({ draft: b })} />}
        {tab === "own" && <OwnMemo build={draft} cases={cases} reader={reader} onAdd={(c) => { update({ cases: [...cases, c] }); open(c.id); }} />}
        {tab === "builds" && <Builds history={history} live={base} onBack={(b) => update({ base: b, draft: b })} />}
      </section>
    </main>
    <footer>Memos, offices and people are invented. Your draft and your own memos stay in this browser and are sent only to be run.</footer>
  </>;
}

function readerNote(r: RunResult, reader: ReaderKind, busy: boolean): string {
  if (reader === "model" && busy) return "Asking the live model";
  if (!r.reads) return "You see answers of the rule-based reader. No model was asked.";
  const total = r.reads.model + r.reads.rules;
  if (!r.reads.rules) return `The live model read all ${total} memos.`;
  const why = [...new Set(Object.values(r.reads.why))];
  const who = r.reads.model ? `The live model read ${r.reads.model} of ${total} memos, the rule-based reader the rest`
    : "You see answers of the rule-based reader";
  return `${who}: ${why[0]}${why.length > 1 ? `, and ${why.length - 1} more reasons` : ""}.`;
}
