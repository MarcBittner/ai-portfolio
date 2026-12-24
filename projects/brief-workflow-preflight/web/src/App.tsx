import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import FlowMap from "./FlowMap";
import Rules from "./Rules";
import TestRun, { type TestOptions } from "./TestRun";
import type { Run } from "./core/dryrun";
import { applyFix, FIX_LABEL } from "./core/fixes";
import { completeSetup, parseWorkflow } from "./core/parse";
import { analyse, briefThatShows, wasReached, type Finding } from "./core/rules";
import { runSheet } from "./core/runsheet";
import { sampleBrief, sampleSetup, sampleWorkflow } from "./core/sample";
import { LEVELS, type Brief, type Setup, type Workflow } from "./core/types";
import { modelReply, plainReply, runTest } from "./run";

const NORMAL: TestOptions = { answer: "yes", breakNode: "", breakMode: "key-expired" };

function download(name: string, text: string, type: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "workflow";

export default function App() {
  const [wf, setWf] = useState<Workflow>(sampleWorkflow);
  const [setup, setSetup] = useState<Setup>(sampleSetup);
  const [brief, setBrief] = useState<Brief>(sampleBrief);
  const [options, setOptions] = useState<TestOptions>(NORMAL);
  const [past, setPast] = useState<Workflow[]>([]);
  const [picked, setPicked] = useState("");
  const [run, setRun] = useState<Run | null>(null);
  const [busy, setBusy] = useState(false);
  const [runError, setRunError] = useState("");
  const [paste, setPaste] = useState("");
  const [pasteError, setPasteError] = useState("");
  const current = useRef<AbortController | null>(null);
  const runPanel = useRef<HTMLDivElement>(null);

  const analysis = useMemo(() => analyse(wf, setup), [wf, setup]);
  const fixes = useMemo(() => new Map(analysis.findings.map((f) => [f.id, applyFix(wf, f, setup)])), [analysis, wf, setup]);
  const stops = analysis.findings.filter((f) => f.severity === "stop");
  const notes = analysis.findings.filter((f) => f.severity === "warn");
  const selected = analysis.findings.find((f) => f.id === picked) ?? stops[0];
  const ran = useMemo(() => new Set(run?.steps.map((s) => s.node)), [run]);

  const test = useCallback(async (w: Workflow, s: Setup, b: Brief, o: TestOptions, ask = modelReply) => {
    current.current?.abort();
    const mine = new AbortController();
    current.current = mine;
    setBusy(true);
    setRunError("");
    try {
      const next = await runTest({ wf: w, setup: s, brief: b, answer: o.answer, breakNode: o.breakNode || undefined, breakMode: o.breakMode }, ask, mine.signal);
      if (!mine.signal.aborted) setRun(next);
    } catch (e) {
      if (mine.signal.aborted) return;
      setRun(null);
      setRunError(e instanceof Error ? e.message : String(e));
    } finally {
      if (current.current === mine) setBusy(false);
    }
  }, []);

  const load = useCallback((w: Workflow, s: Setup, b: Brief) => {
    setWf(w);
    setSetup(s);
    setBrief(b);
    setOptions(NORMAL);
    setPast([]);
    setPicked("");
    setRun(null);
    void test(w, s, b, NORMAL, plainReply);
  }, [test]);
  const reset = useCallback(() => {
    setPaste("");
    setPasteError("");
    load(sampleWorkflow(), sampleSetup(), sampleBrief());
  }, [load]);
  useEffect(() => {
    reset();
    return () => current.current?.abort();
  }, [reset]);

  const change = (next: Workflow) => {
    setPast((p) => [...p, wf]);
    setWf(next);
    setPicked("");
    void test(next, setup, brief, options);
  };
  const fixAll = () => {
    let next = wf;
    for (let i = 0; i < 50; i++) {
      const open = analyse(next, setup).findings.filter((f) => f.severity === "stop");
      const better = open.map((f) => applyFix(next, f, setup)).find(Boolean);
      if (!better) break;
      next = better;
    }
    change(next);
  };
  const undo = () => {
    const before = past[past.length - 1];
    setPast(past.slice(0, -1));
    setWf(before);
    setPicked("");
    void test(before, setup, brief, options);
  };
  const showRun = () => {
    if (window.matchMedia("(max-width: 900px)").matches) runPanel.current?.scrollIntoView({ behavior: "smooth" });
  };
  const show = (f: Finding, b: Brief) => {
    const o: TestOptions =
      f.rule === "silent" ? { ...NORMAL, breakNode: f.node } : f.rule === "review" && f.title.includes("answer is no") ? { ...NORMAL, answer: "no" } : NORMAL;
    setPicked(f.id);
    setBrief(b);
    setOptions(o);
    void test(wf, setup, b, o);
    showRun();
  };

  const check = (text: string) => {
    try {
      const next = parseWorkflow(text);
      const base = { ...setup, sources: setup.sources.filter((s) => next.nodes.some((n) => n.name === s.node)) };
      const s = completeSetup(next, base);
      const form = next.nodes.flatMap((n) => ((n.parameters.formFields as { values?: { fieldLabel?: string }[] } | undefined)?.values ?? []).flatMap((f) => f.fieldLabel ?? []));
      if (form.length) s.fields = s.fields.filter((f) => form.includes(f.name));
      const known: Brief = { ...sampleBrief(), ...brief };
      setPasteError("");
      load(next, s, Object.fromEntries(s.fields.map((f) => [f.name, known[f.name] ?? `Test ${f.name.toLowerCase()}`])));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setPasteError(e instanceof Error ? e.message : String(e));
    }
  };

  const seen = (f: Finding) => wasReached(f, ran);

  const card = (f: Finding, i: number) => {
    const open = f.id === selected?.id;
    const demo = f.severity === "stop" ? briefThatShows(wf, setup, f, brief) : null;
    const fix = fixes.get(f.id);
    return (
      <li key={f.id} className={`finding ${f.severity} ${open ? "open" : ""}`}>
        <button className="title" aria-expanded={open} onClick={() => setPicked(f.id)}><span className="num">{f.severity === "stop" ? i + 1 : "i"}</span>{f.title}</button>
        {open && (
          <div className="body">
            <p>{f.why}{f.settle ? ` ${f.settle}` : ""}</p>
            {f.chain.length > 1 && <p className="chain">{f.chain.map((c, j) => <span key={j}>{c}</span>)}</p>}
            {f.when.length > 0 && <p className="when">Only when {f.when.map((w) => `"${w.node}" is ${w.output === 0 ? "yes" : "no"}`).join(" and ")}.</p>}
            {f.severity === "stop" && run && !seen(f) && <p className="when unseen">The last test run never went this way, so it could not show this.</p>}
            {f.severity === "stop" && (
              <div className="actions">
                {demo && <button onClick={() => show(f, demo)} disabled={busy}>Show it in a test run</button>}
                {fix && <button className="primary" onClick={() => change(fix)}>{FIX_LABEL[f.rule]}</button>}
                {!fix && <p className="hint">There is no safe automatic change for this one. Edit the workflow in n8n, or change the rules below.</p>}
              </div>
            )}
            {f.severity === "warn" && fix && <div className="actions"><button onClick={() => change(fix)}>{FIX_LABEL[f.rule]}</button></div>}
          </div>
        )}
      </li>
    );
  };

  const missed = run?.end === "finished" ? stops.filter((f) => !seen(f)).length : 0;

  return (
    <>
      <header className="top">
        <div><strong>Brief workflow preflight</strong><span>Check an n8n workflow before it touches client work</span></div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <main>
        <section className={`verdict ${stops.length ? "no" : "yes"}`} aria-live="polite">
          <div>
            <p className="name">{wf.name}</p>
            <h1>{stops.length ? "Do not switch this on yet" : "Ready to switch on"}</h1>
            <p>
              {stops.length
                ? `${stops.length} problem${stops.length > 1 ? "s" : ""} could put client material in the wrong hands or send a draft nobody checked.`
                : `No open problem on any route.${notes.length ? ` ${notes.length} thing${notes.length > 1 ? "s" : ""} to settle by hand.` : ""}`}
              {missed > 0 && <b> The last test run finished without an error and never reached {missed} of them.</b>}
            </p>
          </div>
          <div className="actions">
            {stops.some((f) => fixes.get(f.id)) && <button onClick={fixAll}>Fix all {stops.filter((f) => fixes.get(f.id)).length}</button>}
            {past.length > 0 && <button onClick={undo}>Undo last change</button>}
            <button onClick={() => download(`${slug(wf.name)}.json`, JSON.stringify({ ...wf, active: false }, null, 2), "application/json")}>Download workflow</button>
            <button onClick={() => download(`${slug(wf.name)}-run-sheet.md`, runSheet(wf, setup, analysis), "text/markdown")}>Download run sheet</button>
          </div>
        </section>

        <FlowMap wf={wf} setup={setup} findings={analysis.findings} selected={selected} ran={ran} onPick={(n) => {
          const f = analysis.findings.find((x) => x.node === n);
          if (f) setPicked(f.id);
        }} />
        <p className="legend">
          <span className="k ran">ran in the last test</span><span className="k hot">route of the selected problem</span><span className="k added">added by a fix</span>
        </p>

        <div className="work">
          <section className="panel" aria-labelledby="problems-title">
            <h2 id="problems-title">{stops.length ? "What has to change first" : "Nothing blocks the go-live"}</h2>
            <ol className="findings">{stops.map(card)}</ol>
            {notes.length > 0 && <><h3>To settle by hand</h3><ul className="findings">{notes.map(card)}</ul></>}
            <h3>Who is given what</h3>
            <div className="scroll">
              <table>
                <thead><tr><th>Step</th><th>May see</th><th>Is given, on any route</th></tr></thead>
                <tbody>
                  {analysis.received.map((r) => (
                    <tr key={r.node + r.tool.key}>
                      <th scope="row">{r.node}<small>{r.tool.name}</small></th>
                      <td>{LEVELS[r.limit]}</td>
                      <td>{r.items.length ? r.items.map((i) => <span key={i.name} className={`chip ${i.ok ? "" : "bad"}`} title={LEVELS[i.level]}>{i.name}</span>) : "nothing from the brief"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <div ref={runPanel}>
            <TestRun wf={wf} setup={setup} brief={brief} options={options} run={run} busy={busy} error={runError}
              onBrief={setBrief} onOptions={setOptions} onRun={() => void test(wf, setup, brief, options)} />
          </div>
        </div>

        <Rules key={wf.name + past.length} setup={setup} onChange={setSetup} />

        <section className="panel" aria-labelledby="own-title">
          <h2 id="own-title">Check your own workflow</h2>
          <p className="hint">In n8n, open the workflow menu, choose Download, and paste the file here. It is read in your browser and not uploaded. A test run sends only the prompt text to the test model.</p>
          <textarea rows={7} value={paste} onChange={(e) => setPaste(e.target.value)} aria-label="n8n workflow JSON" placeholder='{ "nodes": [ … ], "connections": { … } }' spellCheck={false} />
          {pasteError && <p className="note bad" role="alert">{pasteError}</p>}
          <div className="actions">
            <button className="primary" onClick={() => check(paste)} disabled={!paste.trim()}>Check this workflow</button>
            <button onClick={() => { setPaste(JSON.stringify(wf, null, 2)); setPasteError(""); }}>Copy the workflow above into the box</button>
            <label className="file">Open a file<input type="file" accept=".json,application/json" onChange={async (e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (!f) return;
              if (f.size > 2_000_000) return setPasteError("The file is larger than 2 MB.");
              const text = await f.text();
              setPaste(text);
              check(text);
            }} /></label>
          </div>
        </section>
      </main>
      <footer>All clients, products and tools here are invented. Everything you change stays in this browser tab.</footer>
    </>
  );
}
