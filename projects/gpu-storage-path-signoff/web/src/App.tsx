import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { analyze, getSamples, sign, type Ask, type Finding, type Report, type Samples } from "./api";
import Evidence from "./Evidence";
import { FixFiles, Messages, TextBox } from "./Handover";
import { cellState, LAYER_ORDER, nextStep, parsePromise, promiseField, show } from "./view";

const STORE = "path-signoff";
type Saved = { run: string; design: string | null; captures: Record<string, string>; promise: number | null };
const FRESH: Saved = { run: "run1", design: null, captures: {}, promise: null };

function restore(): Saved {
  try {
    return { ...FRESH, ...JSON.parse(sessionStorage.getItem(STORE) ?? "{}") };
  } catch {
    return FRESH;
  }
}

export default function App() {
  const [samples, setSamples] = useState<Samples | null>(null);
  const [work, setWork] = useState<Saved>(restore);
  const [assume, setAssume] = useState<string[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tries, setTries] = useState(0);
  const [promiseText, setPromiseText] = useState("");
  const [line, setLine] = useState<number | null>(null);
  const [signed, setSigned] = useState<{ fingerprint: string; sheet: string } | null>(null);
  const [refusal, setRefusal] = useState("");
  const typing = useRef(false);
  const evidence = useRef<HTMLElement>(null);
  const sheet = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!samples) getSamples().then((s) => { setSamples(s); setError(""); }, (e: Error) => setError(e.message));
  }, [samples, tries]);

  useEffect(() => {
    try {
      sessionStorage.setItem(STORE, JSON.stringify(work));
    } catch { /* a very large capture is not kept over a reload */ }
  }, [work]);

  const design = work.design ?? samples?.design ?? "";
  const capture = work.captures[work.run] ?? samples?.runs.find((r) => r.key === work.run)?.capture ?? "";
  const ask: Ask = useMemo(() => ({ design, capture, promise: work.promise, assume }), [design, capture, work.promise, assume]);

  useEffect(() => {
    if (!samples) return;
    if (!capture.trim()) {
      setReport(null);
      setError("");
      return;
    }
    const stop = new AbortController();
    setBusy(true);
    analyze(ask, stop.signal).then(
      (r) => { setReport(r); setError(""); setBusy(false); setPromiseText((t) => promiseField(t, r.promise, typing.current)); },
      (e: Error) => { if (e.name !== "AbortError") { setReport(null); setError(e.message); setBusy(false); } },
    );
    return () => stop.abort();
  }, [ask, samples, tries, capture]);

  const change = (part: Partial<Saved>) => {
    setWork((w) => ({ ...w, ...part }));
    setAssume([]);
    setLine(null);
    setRefusal("");
  };
  const reset = () => {
    change(FRESH);
    setSigned(null);
    setTries((n) => n + 1);
  };
  const point = useCallback((n: number) => {
    setLine(n);
    evidence.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, []);
  const setPromise = (text: string) => {
    setPromiseText(text);
    const n = parsePromise(text);
    if (n !== null) change({ promise: n });
  };
  const doSign = async () => {
    setRefusal("");
    try {
      setSigned(await sign({ ...ask, assume: [] }));
      setTimeout(() => sheet.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    } catch (e) {
      setRefusal((e as Error).message);
    }
  };

  const tabs = [...(samples?.runs ?? []), { key: "own", name: "Your node", note: "paste or upload a capture" }];
  const badPromise = promiseText !== "" && parsePromise(promiseText) === null;

  return (
    <>
      <header>
        <div>
          <h1>GPU storage path sign-off</h1>
          <p>
            For the architect who signs joint AI storage designs. Every partner says their part is fine, and the GPUs still
            read too slowly. This page reads one lab node and its switch, finds the layer that holds them back, and says
            which partner moves first. The three sample runs are invented.
          </p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        <div className="controls">
          <div className="tabs" role="group" aria-label="Capture">
            {tabs.map((t) => (
              <button key={t.key} aria-pressed={work.run === t.key} onClick={() => change({ run: t.key })}>
                <b>{t.name}</b><span>{t.note}</span>
              </button>
            ))}
          </div>
          <label className="promise">
            Promise per GPU
            <span><input inputMode="decimal" value={promiseText} aria-invalid={badPromise} disabled={!capture}
              onFocus={() => { typing.current = true; }}
              onBlur={() => { typing.current = false; if (report && parsePromise(promiseText) === null) setPromiseText(String(report.promise)); }}
              onChange={(e) => setPromise(e.target.value)} /> GB/s</span>
            {badPromise && <small className="bad">A number above 0, at most 1000.</small>}
          </label>
        </div>

        {error && (
          <div className="verdict no" role="alert">
            <div><h2>No answer</h2><p>{error}</p></div>
            <button onClick={() => setTries((n) => n + 1)}>Try again</button>
          </div>
        )}
        {!error && !report && (capture || !samples ? <p className="wait">Reading the capture…</p> : (
          <div className="verdict"><div><h2>Bring your own node</h2>
            <p>Run the collector script on the node, then paste or upload what it prints under step 4. Nothing you send is stored
              on the server.</p></div></div>
        ))}

        {report && (
          <div className={busy ? "stale" : ""}>
            <section className={`verdict ${report.signable ? "yes" : "no"}`} aria-live="polite">
              <div>
                <h2>{report.headline}</h2>
                <p>{report.detail}</p>
                <p className="next">{nextStep(report, work.run)}</p>
                {refusal && <p className="bad" role="alert">Not signed. {refusal}</p>}
              </div>
              <button className={report.signable ? "main" : ""} onClick={doSign}>Sign the design</button>
            </section>
            <PathTable r={report} />
            <Plan r={report} assume={assume} setAssume={setAssume} point={point} />
            <Checks r={report} point={point} />
            <div className="two">
              <Messages r={report} />
              <FixFiles r={report} />
            </div>
          </div>
        )}

        {signed && (
          <section ref={sheet}>
            <h2>Signed design sheet</h2>
            {report?.fingerprint === signed.fingerprint
              ? <p className="good">It covers exactly the design and capture on this page. Fingerprint {signed.fingerprint}.</p>
              : <p className="bad">The promise, the design or the capture on this page is not the signed one. This sheet does not cover it.</p>}
            <TextBox text={signed.sheet} file="validated-design.md" />
          </section>
        )}

        {samples && (
          <Evidence refTo={evidence} key={`${work.run}-${tries}`} capture={capture} design={design} line={line} setLine={setLine}
            collector={samples.collector}
            setCapture={(text) => change({ captures: { ...work.captures, [work.run]: text } })}
            setDesign={(text) => change({ design: text, promise: null })} />
        )}
        <p className="legend">The three runs, the partners and all results in the sample are invented.</p>
      </main>
    </>
  );
}

function PathTable({ r }: { r: Report }) {
  const met = r.gates.find((g) => g.key === "speed")!.ok && !r.assumed.length;
  return (
    <section>
      <h2>Where the bytes slow down</h2>
      <p>GB/s each GPU can get from every layer on its way from storage. The lowest one is its ceiling.
        To read {r.promise} a GPU needs a ceiling of {r.needed_ceiling}, because a healthy run
        reaches {Math.round(r.reaches * 100)}% of it.</p>
      <p className="legend phone">On a small screen each GPU shows only its lowest layer and those that are too low.</p>
      <div className="scroll">
        <table className="path">
          <thead><tr><th>GPU</th><th>Measured</th><th>Ceiling</th>{LAYER_ORDER.map((l) => <th key={l}>{r.layers[l]}</th>)}</tr></thead>
          <tbody>{r.gpus.map((g) => (
            <tr key={g.gpu}>
              <th scope="row"><i className="phone">GPU </i>{g.gpu} <span>{g.nic}</span></th>
              <td className={g.measured !== null && g.measured >= r.promise ? "good" : "bad"}>
                <i className="phone">reads </i><b>{show(g.measured)}</b>{g.fit !== "explained" && <small>{g.fit}</small>}</td>
              <td><i className="phone">ceiling </i><b>{show(g.ceiling)}</b></td>
              {LAYER_ORDER.map((l) => {
                const s = cellState(g, l, r.needed_ceiling, met);
                return (
                  <td key={l} className={s} data-layer={r.layers[l]}>
                    {g.shares[l] === undefined ? (l === "path" ? "direct" : "unknown") : show(g.shares[l])}
                    {s === "holds" && <small>holds it back</small>}{s === "low" && <small>also too low</small>}
                  </td>
                );
              })}
            </tr>
          ))}</tbody>
        </table>
      </div>
      <p className="legend"><i className="holds" /> holds this GPU back now <i className="low" /> too low as well, but hidden behind the
        red one <i className="limit" /> lowest layer, high enough</p>
    </section>
  );
}

function Lines({ f, point }: { f: Finding; point: (n: number) => void }) {
  return (
    <span className="lines">Proof: {f.evidence.slice(0, 3).map((e) => (
      <button key={e.line} className="link" title={e.text} onClick={() => point(e.line)}>line {e.line}</button>))}
      {f.evidence.length > 3 && ` and ${f.evidence.length - 3} more`}</span>
  );
}

function Plan({ r, assume, setAssume, point }: { r: Report; assume: string[]; setAssume: (a: string[]) => void; point: (n: number) => void }) {
  const toggle = (id: string) => setAssume(assume.includes(id) ? assume.filter((x) => x !== id) : [...assume, id]);
  const who = (f: Finding) => r.partners[f.owner].name;
  return (
    <section>
      <h2>1. Who fixes what, in this order</h2>
      {r.plan.length > 0 && <p>{r.reachable ? "These fixes are needed, and none can be left out." : "These fixes get as far as the design can go."} If
        all partners start today, the longest takes {r.wait_days} day{r.wait_days === 1 ? "" : "s"}. Tick a fix to see the ceilings with it done.</p>}
      {r.plan.length === 0 && <p>{r.gates.find((g) => g.key === "speed")!.ok
        ? "No fix is needed for the speed." : "The capture shows no fault that explains the speed. See step 2."}</p>}
      {assume.length > 0 && <p className="sum" role="status">With {assume.length} ticked: the slowest GPU gets a ceiling
        of <b>{show(Math.min(...r.gpus.map((g) => g.ceiling)))} GB/s</b>, it needs {r.needed_ceiling}.</p>}
      <ol className="plan">{r.plan.map((s, i) => (
        <li key={s.id}>
          <label><input type="checkbox" checked={assume.includes(s.id)} onChange={() => toggle(s.id)} />
            <span><b>{s.title}</b><em>{who(s)}, {r.partners[s.owner].lead_days} day{r.partners[s.owner].lead_days === 1 ? "" : "s"}</em></span></label>
          <p>{s.why}</p>
          <p><b>Fix:</b> {s.fix}</p>
          <p className="effect">Ceiling of the slowest GPU after this step: <b>{show(s.after)} GB/s</b>.
            {i > 0 && s.alone < s.after && <> Done alone: {show(s.alone)}, so do not test it before the steps above.</>} <Lines f={s} point={point} /></p>
        </li>))}</ol>
      {r.blockers.length > 0 && <><h3>Costs no speed today, but blocks the signature</h3>
        <ul className="rest">{r.blockers.map((f) => <li key={f.id}><b>{f.title}</b> <em>{who(f)}</em><p>{f.why} {f.fix} <Lines f={f} point={point} /></p></li>)}</ul></>}
      {r.leave.length > 0 && <><h3>True, but leave it at this promise</h3>
        <ul className="rest">{r.leave.map((f) => <li key={f.id}><b>{f.title}</b> <em>{who(f)}</em>
          <p>The promise of {r.promise} GB/s {r.gates.find((g) => g.key === "speed")!.ok ? "is met" : "can be met"} with it in
            place. <Lines f={f} point={point} /></p></li>)}</ul></>}
    </section>
  );
}

function Checks({ r, point }: { r: Report; point: (n: number) => void }) {
  return (
    <section>
      <h2>2. What still stands between this run and a signature</h2>
      <ul className="gates">{r.gates.map((g) => (
        <li key={g.key} className={g.ok ? "ok" : "fail"}><span>{g.ok ? "Yes" : "No"}</span><div><b>{g.label}</b><p>{g.detail}</p></div></li>))}</ul>
      {r.changes.length > 0 && <>
        <h3>Changes from the log, checked against the last boot</h3>
        <div className="scroll"><table className="log"><thead><tr><th>When</th><th>Fix</th><th>What was done</th><th>Now</th></tr></thead>
          <tbody>{r.changes.map((c) => (
            <tr key={c.line} className={/lost|did not/.test(c.status) ? "lost" : ""}>
              <td>{c.when}</td><td><button className="link" onClick={() => point(c.line)}>{c.id}</button></td><td>{c.note}</td><td><b>{c.status}</b></td>
            </tr>))}</tbody></table></div></>}
    </section>
  );
}
