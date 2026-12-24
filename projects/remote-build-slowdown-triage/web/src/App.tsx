import { useCallback, useEffect, useRef, useState, type ClipboardEvent } from "react";
import { analyze, Refused, sample } from "./api";
import Path from "./Path";
import type { Problem, Result } from "./types";
import { cutOff, predicted, span, together } from "./view";

interface Inputs { baseline: Blob; slow: Blob; label: string }

export default function App() {
  const [result, setResult] = useState<Result | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [inputs, setInputs] = useState<Inputs | null>(null);
  const [busy, setBusy] = useState(true);
  const [open, setOpen] = useState<string | null>(null);
  const [fixed, setFixed] = useState<Set<number>>(new Set());
  const [round, setRound] = useState(0);
  const latest = useRef(0);
  const top = useRef<HTMLDivElement>(null);

  const run = useCallback(async (load: () => Promise<Inputs>, allowPartial = false) => {
    const mine = ++latest.current;
    setBusy(true);
    setProblem(null);
    try {
      const next = await load();
      if (mine !== latest.current) return;
      setInputs(next);
      const r = await analyze(next.baseline, next.slow, allowPartial);
      if (mine !== latest.current) return;
      setResult(r);
      setOpen(null);
      setFixed(new Set());
    } catch (e) {
      if (mine !== latest.current) return;
      setResult(null);
      setProblem(e instanceof Refused ? e.problem : { error: "Something went wrong on this page. Reload it to start again.", code: "other" });
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }, []);

  const loadSample = useCallback(async (): Promise<Inputs> => {
    const [b, s] = await Promise.all([sample("baseline"), sample("slow")]);
    return { baseline: new Blob([b]), slow: new Blob([s]), label: "Invented sample: last week's CI run against Monday's" };
  }, []);

  useEffect(() => void run(loadSample), [run, loadSample]);

  const show = () => top.current?.scrollIntoView({ behavior: "smooth" });

  const reset = () => {
    setRound((n) => n + 1);
    void run(loadSample).then(show);
  };

  const tryCutOff = () =>
    void run(async () => {
      const [b, s] = await Promise.all([sample("baseline"), sample("slow")]);
      return { baseline: new Blob([b]), slow: new Blob([cutOff(s)]), label: "Invented sample, with Monday's log cut off part way" };
    }).then(show);

  return (
    <main>
      <header ref={top}>
        <div>
          <h1>Slow build triage</h1>
          <p className="lead">A customer says their remote build got slow. Is it our platform or their change?</p>
          <p>For the engineer on call at a remote build service. It compares the Bazel execution logs of a good run and a slow run, names the causes, and shows what each fix would save.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <p className="source" aria-live="polite">{busy ? "Replaying the build…" : result || problem ? inputs?.label : ""}</p>

      {problem && (
        <section className="refused" role="alert">
          <h2>Not analysed</h2>
          <p>{problem.error}</p>
          {problem.code === "truncated" && inputs && !!problem.complete && (
            <>
              <p>Ask for the whole file if you can. Or read what arrived, marked as partial.</p>
              <button className="primary" disabled={busy} onClick={() => void run(async () => inputs, true).then(show)}>
                Use the {problem.complete} complete actions
              </button>
            </>
          )}
          {["offline", "busy"].includes(problem.code) && (
            <button className="primary" disabled={busy} onClick={() => void run(inputs ? async () => inputs : loadSample)}>Try again</button>
          )}
        </section>
      )}

      {result && <Answer r={result} open={open} setOpen={setOpen} fixed={fixed} setFixed={setFixed} />}

      <Own key={round} onCompare={(i) => void run(async () => i).then(show)} onCutOff={tryCutOff} />
    </main>
  );
}

interface AnswerProps {
  r: Result;
  open: string | null;
  setOpen: (id: string | null) => void;
  fixed: Set<number>;
  setFixed: (s: Set<number>) => void;
}

function Answer({ r, open, setOpen, fixed, setFixed }: AnswerProps) {
  const [copied, setCopied] = useState("");
  const chosen = r.factors.find((f) => f.id === open);
  const evidence = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Braces matter: newer browsers return a promise here, which React would call as a cleanup.
    evidence.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [open]);
  useEffect(() => setCopied(""), [r]);
  const sum = together(r, fixed);
  const total = r.factors.reduce((n, f) => n + Math.max(f.seconds, 0), 0);
  const toggle = (i: number) => {
    const next = new Set(fixed);
    if (!next.delete(i)) next.add(i);
    setFixed(next);
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(r.reply);
      setCopied("Copied");
    } catch {
      setCopied("This browser blocked copying. Select the text and copy it.");
    }
  };

  return (
    <>
      <section className={`verdict ${r.verdict}`}>
        <h2>{r.headline}</h2>
        <dl>
          <div><dt>Baseline</dt><dd>{span(r.base.observed || r.replayNone)}</dd><dd className="small">{r.base.hits} of {r.base.actions} cached</dd></div>
          <div><dt>Slow build</dt><dd>{span(r.slow.observed || r.replayAll)}</dd><dd className="small">{r.slow.hits} of {r.slow.actions} cached</dd></div>
          <div><dt>Confidence</dt><dd>{r.confidence}</dd>{r.factors.length > 0 && <dd className="small">{span(Math.abs(r.residual))} not explained</dd>}</div>
        </dl>
        {total > 0 && (
          <div className="split" role="img" aria-label={r.factors.map((f) => `${f.name} ${span(f.seconds)}`).join(", ")}>
            {r.factors.filter((f) => f.seconds > 0).map((f) => (
              <span key={f.id} className={`f-${f.id}`} style={{ width: `${(100 * f.seconds) / total}%` }} title={`${f.name}: ${span(f.seconds)}`} />
            ))}
          </div>
        )}
        {r.warnings.map((w) => <p key={w} className="warn">{w}</p>)}
      </section>

      {r.factors.length > 0 && (
        <section>
          <h2>Causes</h2>
          <p className="hint">Press a cause to see its evidence and the next step. Tick “Fixed” to see the build time without it.</p>
          <div className="scroll">
            <table className="causes">
              <thead><tr><th>Fixed</th><th>Cause</th><th>Whose</th><th className="num">Share of the delay</th><th className="num">Saved if only this is fixed</th><th className="num">Actions (in the chain below)</th></tr></thead>
              <tbody>
                {r.factors.map((f, i) => (
                  <tr key={f.id} className={open === f.id ? "open" : ""}>
                    <td><input type="checkbox" checked={fixed.has(i)} onChange={() => toggle(i)} aria-label={`Fixed: ${f.name}`} /></td>
                    <td><button className="link" aria-expanded={open === f.id} onClick={() => setOpen(open === f.id ? null : f.id)}><i className={`swatch f-${f.id}`} />{f.name}</button></td>
                    <td><span className={`tag ${f.side}`}>{f.side === "platform" ? "Ours" : "Theirs"}</span></td>
                    <td className="num" data-label="Share of the delay">{span(f.seconds)}</td>
                    <td className="num" data-label="Saved if only this is fixed">{span(f.alone)}</td>
                    <td className="num" data-label="Actions (in the chain below)">{f.actions} ({f.onPath})</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="whatif" aria-live="polite">
            {fixed.size === 0 ? "Nothing ticked: the build takes " : `With ${fixed.size} fixed, the build would take `}
            <strong>{span(predicted(r, fixed))}</strong>
            {fixed.size > 0 && <> instead of {span(predicted(r, new Set()))}</>}.
            {fixed.size > 1 && Math.abs(sum.apart - sum.saved) >= 1 && (
              <> Together they save {span(sum.saved)}, not the {span(sum.apart)} you get by adding up the single savings, because the causes affect the same actions.</>
            )}
          </p>
          {chosen && (
            <div className="evidence" ref={evidence}>
              <h3>{chosen.name}</h3>
              <p><strong>Next step:</strong> {chosen.fix}</p>
              <div className="scroll">
                <table className="proof">
                  <thead><tr><th>Action</th><th>Why</th><th className="num">Before</th><th className="num">Slow build</th></tr></thead>
                  <tbody>
                    {chosen.evidence.map((e, n) => (
                      <tr key={n}><td><code>{e.action}</code></td><td className="why">{e.detail}</td><td className="num" data-label="Before">{e.before.toFixed(1)}s</td><td className="num" data-label="Slow build">{e.after.toFixed(1)}s</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {chosen.actions > chosen.evidence.length && <p className="hint">{chosen.evidence.length} of {chosen.actions} actions shown.</p>}
            </div>
          )}
        </section>
      )}

      {r.path.length > 0 && r.factors.length > 0 && <Path r={r} />}

      <section>
        <h2>Reply to the customer</h2>
        <textarea readOnly rows={17} value={r.reply} aria-label="Draft reply" />
        <p><button onClick={() => void copy()}>Copy reply</button> <span aria-live="polite">{copied}</span></p>
      </section>
    </>
  );
}

function Own({ onCompare, onCutOff }: { onCompare: (i: Inputs) => void; onCutOff: () => void }) {
  const [files, setFiles] = useState<{ baseline?: File; slow?: File }>({});
  const [text, setText] = useState({ baseline: "", slow: "" });
  // A large log drawn into a text box freezes the browser, so it is held aside instead.
  const [held, setHeld] = useState<{ baseline?: Blob; slow?: Blob }>({});
  const paste = (k: "baseline" | "slow", e: ClipboardEvent<HTMLTextAreaElement>) => {
    const log = e.clipboardData.getData("text");
    if (log.length <= 50_000) return;
    e.preventDefault();
    setHeld((h) => ({ ...h, [k]: new Blob([log]) }));
    setText((t) => ({ ...t, [k]: "" }));
  };
  const pick = (k: "baseline" | "slow") => files[k] ?? held[k] ?? (text[k].trim() ? new Blob([text[k]]) : null);
  const baseline = pick("baseline");
  const slow = pick("slow");

  return (
    <section>
      <h2>Your own logs</h2>
      <p>Two runs of the same build, each made with <code>--execution_log_json_file=run.json</code>. Up to 16 MB each. The server reads them in memory and does not keep them.</p>
      <div className="two">
        {(["baseline", "slow"] as const).map((k) => (
          <fieldset key={k}>
            <legend>{k === "baseline" ? "Baseline (the good run)" : "Slow run"}</legend>
            <input type="file" accept=".json,application/json" aria-label={`${k} log file`} onChange={(e) => setFiles((f) => ({ ...f, [k]: e.target.files?.[0] }))} />
            <textarea rows={4} placeholder="or paste the log here" aria-label={`${k} log text`} value={text[k]} onPaste={(e) => paste(k, e)}
              onChange={(e) => { setText((t) => ({ ...t, [k]: e.target.value })); setHeld((h) => ({ ...h, [k]: undefined })); }} />
            {held[k] && !files[k] && <p className="hint">Holding a pasted log of {Math.ceil(held[k]!.size / 1024)} KB, not drawn in the box.</p>}
          </fieldset>
        ))}
      </div>
      <p className="row">
        <button className="primary" disabled={!baseline || !slow} onClick={() => onCompare({ baseline: baseline!, slow: slow!, label: "Your logs" })}>Compare these two logs</button>
        <button onClick={onCutOff}>Try a cut-off upload</button>
        <a href="/api/sample/baseline.json" download>Download sample baseline log</a>
        <a href="/api/sample/slow.json" download>Download sample slow log</a>
      </p>
      {(!baseline || !slow) && <p className="hint">Add both logs to compare them. “Try a cut-off upload” sends the sample with the end of Monday’s log missing.</p>}
    </section>
  );
}
