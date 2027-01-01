import { useEffect, useRef, useState } from "react";
import { get, post } from "./api";
import Detail from "./Detail";
import Files, { type Side } from "./Files";
import type { Checked, Pair, Quick } from "./types";
import { addedLines, advice, cacheSays, changes, isTree, mayKeep, nextStep, realCell, realSays } from "./view";

const KEEP = "shared-cache-trust-gate";

function kept(): Pair | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEEP) ?? "null");
    return isTree(saved?.main) && isTree(saved?.change) ? saved : null;
  } catch {
    return null;
  }
}

export default function App() {
  const [pair, setPair] = useState<Pair | null>(null);
  const [quick, setQuick] = useState<Quick[] | null>(null);
  const [checked, setChecked] = useState<Checked | null>(null);
  const [busy, setBusy] = useState("");
  const [stale, setStale] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState<{ text: string; lines: string[] } | null>(null);
  const [selected, setSelected] = useState("");
  const [open, setOpen] = useState<{ side: Side; file: string }>({ side: "change", file: "BUILD" });
  const latest = useRef<AbortController | null>(null);
  const detail = useRef<HTMLElement>(null);
  const verdicts = useRef<HTMLElement>(null);
  const editor = useRef<HTMLElement>(null);

  async function work(label: string, job: (signal: AbortSignal) => Promise<void>) {
    latest.current?.abort();
    const mine = (latest.current = new AbortController());
    setBusy(label);
    setError("");
    try {
      await job(mine.signal);
    } catch (e) {
      if (latest.current === mine) setError((e as Error).message);
    } finally {
      if (latest.current === mine) setBusy("");
    }
  }

  function keep(next: Pair) {
    setPair(next);
    try {
      sessionStorage.setItem(KEEP, JSON.stringify(next));
    } catch {
      // Storage may be switched off; the page then forgets edits on reload.
    }
  }

  function look(next: Pair) {
    return work("Asking the shared cache", async (signal) => {
      const got = await post("/api/ordinary", next, signal);
      if (!signal.aborted) setQuick(got.targets);
    });
  }

  function run(next: Pair, said: typeof note = null) {
    return work("Running every target twice", async (signal) => {
      const got: Checked = await post("/api/check", next, signal);
      if (signal.aborted) return;
      setQuick(got.targets);
      setChecked(got);
      setStale(false);
      setNote(said);
      const rank = ["failed", "wrong", "blocked", "stopped", "hold", "unstable", "share"];
      const worst = [...got.targets].sort(
        (a, b) => Number(got.hidden_failures.includes(b.name)) - Number(got.hidden_failures.includes(a.name)) || rank.indexOf(a.verdict) - rank.indexOf(b.verdict),
      );
      setSelected(worst[0]?.name ?? "");
    });
  }

  async function reset() {
    await work("Loading the sample", async (signal) => {
      const sample = (await get("/api/sample")) as Pair;
      if (signal.aborted) return;
      keep(sample);
      setChecked(null);
      setQuick(null);
      setStale(false);
      setNote(null);
      setOpen({ side: "change", file: "BUILD" });
      await look(sample);
    });
  }

  useEffect(() => {
    const saved = kept();
    if (saved) {
      setPair(saved);
      look(saved);
    } else reset();
  }, []);

  function edit(next: Pair) {
    latest.current?.abort();
    setBusy("");
    setError("");
    keep(next);
    setStale(true);
    setNote(null);
  }

  function declare(add: Record<string, [string, string][]>) {
    if (!pair) return;
    const before = pair.change.files.BUILD;
    work("Editing BUILD", async (signal) => {
      const { build } = await post("/api/declare", { build: before, add }, signal);
      if (signal.aborted) return;
      const next = { ...pair, change: { ...pair.change, files: { ...pair.change.files, BUILD: build } } };
      keep(next);
      setStale(true);
      await run(next, { text: "Added to BUILD:", lines: addedLines(before, build) });
    });
  }

  function restore(file: string) {
    if (!pair) return;
    const next = { ...pair, change: { ...pair.change, files: { ...pair.change.files, [file]: pair.main.files[file] } } };
    keep(next);
    setStale(true);
    run(next, { text: `${file} is back to what main has.`, lines: [] });
  }

  function show(file: string) {
    setOpen({ side: "change", file });
    editor.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function pick(name: string) {
    setSelected(name);
    if (window.matchMedia("(max-width: 900px)").matches) detail.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const cache = quick && cacheSays(quick);
  const real = checked && realSays(checked);
  const step = checked && pair && !stale ? nextStep(checked, pair) : null;
  const target = checked?.targets.find((t) => t.name === selected);
  const moved = pair ? changes(pair) : [];

  return (
    <main>
      <header>
        <p className="brand">Shared cache trust gate</p>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <h1>CI is green because the build cache says so. Is it true?</h1>
      <p className="lead">
        For the people who run CI and the build cache. In the sample, a coding agent raised the batch limit of an inference gateway and added a route.
        The shared cache found matching keys and ran almost nothing. This page runs each target for real, notes what it reads, and says which results the cache may keep.
      </p>
      <p className="moved">
        <b>Changed against main:</b> {moved.length ? moved.slice(0, 8).map((c) => <span key={c.name}><code>{c.name}</code> {c.how}</span>) : "nothing"}
        {moved.length > 8 && <span>and {moved.length - 8} more</span>}
      </p>

      <section ref={verdicts} className={"verdicts" + (stale ? " stale" : "")} aria-live="polite">
        <div className={"panel " + (!cache ? "" : cache.good ? "good" : "bad")}>
          <h2>The shared cache says</h2>
          <p className="word">{cache?.word ?? "…"}</p>
          <p>{cache?.line ?? (error ? "No answer yet." : "Asking the cache.")}</p>
        </div>
        <div className={"panel " + (!real ? "" : real.good ? "good" : "bad")}>
          <h2>A real run says</h2>
          <p className="word">{real?.word ?? "Not run yet"}</p>
          <p>{real?.line ?? "Each target is run twice in a locked sandbox."}</p>
        </div>
      </section>

      {error && <p className="error" role="alert">{error}</p>}

      <section className="next" aria-live="polite">
        {note && !stale && (
          <p className="note">{note.text} {note.lines.map((l, i) => <code key={i}>{l}</code>)}</p>
        )}
        {checked && !stale && <p className="advice">{advice(checked)}</p>}
        {stale && !busy && <p className="advice">The files changed, so the results below are from before. Run again.</p>}
        {(!checked || stale || busy) && (
          <button className="main" disabled={!pair || !!busy} onClick={() => pair && run(pair)}>
            {busy ? busy + "…" : "Run it for real"}
          </button>
        )}
        {!busy && step?.kind === "declare" && (
          <>
            <p>{Object.keys(step.add).length === 1 ? "One target uses" : `${Object.keys(step.add).length} targets use`} something that BUILD does not name, so the key cannot notice when it changes:</p>
            <ul>{Object.entries(step.add).map(([name, adds]) => <li key={name}><code>{name}</code> needs {adds.map(([list, entry]) => <span key={list + entry}><code>{entry}</code> in {list} </span>)}</li>)}</ul>
            <button className="main" onClick={() => declare(step.add)}>Add the missing inputs to BUILD</button>
          </>
        )}
        {!busy && step?.kind === "restore" && (
          <>
            <p>The failure in <code>{step.target}</code> is now visible in any run, with or without the cache. It read {step.files.length === 1 ? "one changed file" : "these changed files"}:</p>
            <div className="row">{step.files.map((f) => (
              <span key={f} className="row">
                <button className="main" onClick={() => restore(f)}>Put back main's {f}</button>
                <button className="quiet" onClick={() => show(f)}>Edit {f}</button>
              </span>
            ))}</div>
          </>
        )}
        {!busy && step?.kind === "open" && (
          <>
            <p><code>{step.target}</code>: {step.hint}</p>
            <button className="main" onClick={() => show(step.file)}>Edit {step.file}</button>
          </>
        )}
        {!busy && step?.kind === "none" && <p>Every result has a complete key and came out the same twice.</p>}
      </section>

      <div className="split">
        <section className={stale ? "stale" : ""}>
          <h2>Targets</h2>
          <div className="scroll">
            <table className="targets">
              <thead><tr><th>Target</th><th>May the cache keep it?</th><th>Shared cache</th><th>Real run</th></tr></thead>
              <tbody>
                {(checked?.targets ?? quick ?? []).map((t) => {
                  const full = checked?.targets.find((c) => c.name === t.name);
                  const keepIt = full && mayKeep(full);
                  return (
                    <tr key={t.name} className={full && selected === t.name ? "on" : ""} onClick={() => full && pick(t.name)}>
                      <td>{full ? <button className="link" aria-pressed={selected === t.name}>{t.name}</button> : t.name}{t.test && <small> test</small>}</td>
                      <td>{keepIt ? <span className={"tag " + keepIt.tone}>{keepIt.text}</span> : "run it to know"}</td>
                      <td data-head="Cache: ">{t.cached ? "passed, not run" : { ok: "ran, passed", failed: "ran, failed", stopped: "stopped", blocked: "not run" }[t.served.status]}</td>
                      <td data-head="Real run: ">{full ? realCell(full) : "not run yet"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {checked && <p className="small">Four builds ran in {checked.seconds} s: main to fill the cache, this change through the cache, and this change twice for real. A target whose two runs differ is run up to three more times to find the cause.</p>}
        </section>
        <section ref={detail} className={stale ? "stale" : ""}>
          {target ? <Detail t={target} /> : (
            <>
              <h2>Why a target is trusted or not</h2>
              <p>After the run, this box shows what a target read, which of it is in its key, and how its real output differs from the cached one.</p>
            </>
          )}
        </section>
      </div>

      <section ref={editor}>
        {pair && <Files pair={pair} open={open} setOpen={setOpen} edit={edit} />}
        {stale && pair && (
          <p className="row again">
            <button className="main" disabled={!!busy} onClick={() => { run(pair); verdicts.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }}>Run these files for real</button>
            The files changed since the last run.
          </p>
        )}
      </section>

      <footer>
        The repository, the change and the routes are invented. The runs are real: Python scripts in a process that the kernel stops from opening files, starting programs or using the network.
        Your files are sent for the run and not stored. This page keeps them in this browser tab.
      </footer>
    </main>
  );
}
