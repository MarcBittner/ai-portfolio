import { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { PARAMS, featureAt, parse, run } from "../src/lang";
import { applyEdit, type Change, type Edit } from "../src/codemod";
import { Session, type Mode, type Reply } from "../src/sync";
import { FILES, REQUESTS } from "../src/samples";
import { createEditor } from "./editor";
import { Viewport } from "./viewport";

interface Plan { ok: boolean; by: string; note?: string; reason?: string; summary?: string; edit?: Edit; change?: Change; source?: string; error?: string }
interface Evals { classes: { name: string; passed: number; total: number }[]; rows: { class: string; request: string; got: string; pass: boolean }[] }
interface Stats { engineMs: number; drawMs: number; rebuilt: number; reused: number }

const FIRST = "bracket.part";

function App() {
  const editorHost = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const editor = useRef<ReturnType<typeof createEditor> | null>(null);
  const viewport = useRef<Viewport | null>(null);
  const worker = useRef<Worker | null>(null);
  const session = useMemo(() => new Session(FIRST), []);
  const sources = useRef<Record<string, string>>({ ...FILES });
  const sent = useRef(new Map<number, number>());
  const delay = useRef(250);

  const [file, setFile] = useState(FIRST);
  const [source, setSource] = useState(FILES[FIRST]);
  const [selected, setSelected] = useState<string>();
  const [tick, setTick] = useState(0);
  const [mode, setMode] = useState<Mode>("guarded");
  const [lag, setLag] = useState(250);
  const [stats, setStats] = useState<Stats>();
  const [request, setRequest] = useState(REQUESTS[0]);
  const [plan, setPlan] = useState<Plan>();
  const [busy, setBusy] = useState(false);
  const [evals, setEvals] = useState<Evals>();
  const [problem, setProblem] = useState("");

  const bump = () => setTick((t) => t + 1);

  const execute = (name: string, text: string, wait = delay.current) => {
    const job = session.submit(name, text);
    sent.current.set(job.revision, performance.now());
    worker.current!.postMessage({ ...job, delay: wait });
    bump();
  };

  useEffect(() => {
    worker.current = new Worker("/worker.js");
    viewport.current = new Viewport(canvas.current!, (id) => {
      setSelected(id);
      const parsed = parse(sources.current[session.active]);
      const s = parsed.ok ? parsed.program.statements.find((x) => x.name === id) : undefined;
      if (s) editor.current!.reveal(s.span.from);
    });
    editor.current = createEditor(
      editorHost.current!,
      (text) => {
        sources.current[session.active] = text;
        setSource(text);
        setProblem("");
        execute(session.active, text);
      },
      (pos) => {
        const parsed = parse(sources.current[session.active]);
        if (parsed.ok) setSelected(featureAt(parsed.program, pos));
      },
    );
    worker.current.onmessage = (e: MessageEvent<Reply>) => {
      const entry = session.receive(e.data);
      const started = sent.current.get(e.data.revision);
      sent.current.delete(e.data.revision);
      if (entry.outcome === "applied" && session.view.revision === e.data.revision) {
        const t = performance.now();
        const counts = viewport.current!.update(session.view.solids);
        setStats({ engineMs: Math.round(t - (started ?? t)), drawMs: Math.round((performance.now() - t) * 10) / 10, ...counts });
      }
      bump();
    };
    editor.current.open(FIRST, FILES[FIRST]);
    execute(FIRST, FILES[FIRST], 0);
    return () => { worker.current?.terminate(); viewport.current?.dispose(); editor.current?.view.destroy(); };
  }, []);

  const parsed = useMemo(() => parse(source), [source]);
  const scene = useMemo(() => run(source), [source]);
  const statements = parsed.ok ? parsed.program.statements : [];
  const picked = statements.find((s) => s.name === selected);

  useEffect(() => { viewport.current?.select(selected); }, [selected, tick]);
  useEffect(() => { editor.current?.mark({ selected: picked?.span, error: scene.ok ? undefined : scene.error.span }); }, [selected, source, file]);

  const openFile = (name: string) => {
    if (name === session.active) return;
    session.open(name);
    setFile(name);
    setSelected(undefined);
    setPlan(undefined);
    editor.current!.open(name, sources.current[name]);
    setSource(sources.current[name]);
    viewport.current!.update(session.view.solids);
    execute(name, sources.current[name]);
  };

  // Recomputed against the live text, so a proposal made before further typing cannot land on stale offsets.
  const edit = (e: Edit) => {
    const view = editor.current!.view;
    const result = applyEdit(view.state.doc.toString(), e);
    if (!result.ok) return setProblem(result.reason);
    view.dispatch({ changes: result.change });
    return true;
  };

  const race = () => {
    openFile("bracket.part");
    const steps = [{ value: 40, wait: 1600 }, { value: 26, wait: 900 }, { value: 12, wait: 150 }];
    delay.current = 0;
    for (const step of steps) {
      delay.current = step.wait;
      if (!edit({ op: "set", target: "boss", param: "height", value: step.value })) break;
    }
    delay.current = lag;
    setSelected("boss");
  };

  const switchMode = (next: Mode) => {
    session.mode = next;
    setMode(next);
    execute(session.active, sources.current[session.active], 0);
  };

  const ask = async (live: boolean) => {
    setBusy(true);
    setPlan(undefined);
    try {
      const res = await fetch("/api/plan", { method: "POST", body: JSON.stringify({ request, source: sources.current[session.active], live }) });
      const body = (await res.json()) as Plan;
      setPlan(res.ok ? body : { ok: false, by: "", reason: body.error });
    } catch {
      setPlan({ ok: false, by: "", reason: "The server did not answer." });
    }
    setBusy(false);
  };

  const showEval = async () => setEvals((await (await fetch("/api/eval")).json()) as Evals);

  const lastSolid = scene.ok ? scene.solids.find((s) => s.id === selected) : undefined;
  const status = !scene.ok ? ["bad", `Code error: ${scene.error.message}. Showing the last model that ran.`]
    : session.inSync() ? ["good", "3D view matches the code"]
    : session.pending() ? ["wait", "Engine is running…"]
    : ["bad", "3D view is STALE: it does not match the code"];

  return (
    <>
      <header>
        <h1>Code-synced part modeler</h1>
        <p>Edit the code, click the 3D part, or ask for a change. All three stay in step, even when the engine replies late and out of order.</p>
        <div className="actions">
          <button className="primary" id="race" onClick={race}>Send 3 fast edits, slowest first</button>
          <label><input type="checkbox" id="naive" checked={mode === "naive"} onChange={(e) => switchMode(e.target.checked ? "naive" : "guarded")} /> turn the stale-reply guard off</label>
          <label>engine delay <input type="range" min="0" max="2000" step="50" value={lag} onChange={(e) => { delay.current = Number(e.target.value); setLag(delay.current); }} /> {lag} ms</label>
        </div>
      </header>
      <main>
        <section className="code">
          <nav>{Object.keys(FILES).map((f) => <button key={f} className={f === file ? "tab on" : "tab"} onClick={() => openFile(f)}>{f}</button>)}</nav>
          <div className="editor" ref={editorHost} />
        </section>
        <section className="view">
          <div id="status" className={`status ${status[0]}`}>{status[1]}</div>
          <canvas ref={canvas} aria-label="3D view of the part. Click a shape to select it." />
          <div className="perf" id="perf">
            {stats && <>revision {session.view.revision} · engine {stats.engineMs} ms · redraw {stats.drawMs} ms · rebuilt {stats.rebuilt}, reused {stats.reused} meshes</>}
          </div>
        </section>
        <aside>
          <h2>Selection</h2>
          <div className="chips">
            {statements.filter((s) => s.kind === "feature").map((s) => <button key={s.name} className={s.name === selected ? "chip on" : "chip"} onClick={() => setSelected(s.name)}>{s.name}</button>)}
          </div>
          {picked?.kind === "feature" ? (
            <form id="inspector" onSubmit={(e) => e.preventDefault()}>
              <b>{picked.name}</b> <small>{picked.shape}</small>
              {PARAMS[picked.shape].map((p) => {
                const arg = picked.args.find((a) => a.name === p);
                if (!arg && !lastSolid) return null;
                const written = arg ? source.slice(arg.value.span.from, arg.value.span.to) : "";
                return (
                  <label key={`${file}.${picked.name}.${p}.${written}`}>
                    <span>{p}</span>
                    <input name={p} type="number" step="any" defaultValue={lastSolid?.[p as "x"]}
                      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
                      onBlur={(e) => { const v = e.currentTarget.valueAsNumber; if (Number.isFinite(v) && v !== lastSolid?.[p as "x"]) edit({ op: "set", target: picked.name, param: p, value: v }); }} />
                    <small>{arg && !/^-?[\d.]+$/.test(written) ? written : ""}</small>
                  </label>
                );
              })}
              {picked.shape === "box" && <button type="button" id="addhole" onClick={() => edit({ op: "addHole", target: picked.name })}>Add a hole</button>}
            </form>
          ) : <p className="hint">Click a shape in the 3D view, or put the cursor on its line.</p>}
          {problem && <p className="warn">{problem}</p>}

          <h2>Ask for a change</h2>
          <input id="request" value={request} maxLength={300} onChange={(e) => setRequest(e.target.value)} />
          <div className="chips">{REQUESTS.map((r) => <button key={r} className="chip" onClick={() => { setRequest(r); setPlan(undefined); }}>{r}</button>)}</div>
          <div className="actions">
            <button id="plan" disabled={busy} onClick={() => ask(false)}>Propose (rules)</button>
            <button id="live" disabled={busy} onClick={() => ask(true)}>Propose (live model)</button>
          </div>
          {busy && <p className="hint">Waiting for an answer. The free model can take up to a minute.</p>}
          {plan && (
            <div id="proposal" className={plan.ok ? "card" : "card refused"}>
              <b>{plan.ok ? plan.summary : plan.reason}</b>
              <small>proposed by {plan.by || "server"}{plan.note ? `. ${plan.note}` : ""}</small>
              {plan.ok && <button id="apply" onClick={() => { if (edit(plan.edit!)) { setSelected(plan.edit!.op === "variable" ? undefined : plan.edit!.target); setPlan(undefined); } }}>Apply to the code</button>}
            </div>
          )}

          <h2>Engine replies</h2>
          <ol id="log">
            {session.log.slice(0, 6).map((l) => <li key={l.revision} className={l.outcome}><b>r{l.revision}</b> {l.file} · {l.outcome}: {l.note}</li>)}
          </ol>

          <h2>Planner checks</h2>
          <button id="evals" onClick={showEval}>Run the labelled cases</button>
          {evals && (
            <table id="evaltable"><tbody>
              {evals.classes.map((c) => <tr key={c.name}><td>{c.name}</td><td>{c.passed}/{c.total}</td></tr>)}
            </tbody></table>
          )}
          <p className="hint"><a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/code-synced-part-modeler">Code and technical details</a></p>
        </aside>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
