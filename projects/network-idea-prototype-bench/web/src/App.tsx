import { useEffect, useState } from "react";
import { Example, Filter, LABELS, OPS, Result, Spec, Start, Value, show } from "./model";

async function api<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That value is not allowed.");
  return data as T;
}

export function App() {
  const [start, setStart] = useState<Start>();
  const [need, setNeed] = useState("");
  const [examples, setExamples] = useState<Example[]>([]);
  const [spec, setSpec] = useState<Spec>();
  const [author, setAuthor] = useState({ by: "", note: "" });
  const [result, setResult] = useState<Result>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [file, setFile] = useState("prototype.py");
  const [url, setUrl] = useState("");
  const [pick, setPick] = useState("CKT-101");

  useEffect(() => {
    api<Start>("/api/start").then((s) => {
      setStart(s);
      setNeed(s.samples[0].need);
      setExamples(s.samples[0].examples);
    }).catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    setUrl("");
    if (!spec) { setResult(undefined); return; }
    let current = true;
    api<Result>("/api/evaluate", { spec, examples })
      .then((r) => { if (current) { setResult(r); setError(""); } })
      .catch((e: Error) => { if (current) { setResult(undefined); setError(e.message); } });
    return () => { current = false; };
  }, [spec, examples]);

  async function draft(useModel: boolean) {
    setBusy(true);
    setError("");
    try {
      const out = await api<{ spec: Spec; drafted_by: string; note: string }>("/api/draft", { need, use_model: useModel });
      setAuthor({ by: out.drafted_by, note: out.note });
      setSpec(out.spec);
    } catch (e) {
      setSpec(undefined);
      setError((e as Error).message);
    }
    setBusy(false);
  }

  function setFilter(index: number, change: Partial<Filter>) {
    setSpec({ ...spec!, filters: spec!.filters.map((f, i) => (i === index ? { ...f, ...change } : f)) });
  }

  function valueInput(f: Filter, i: number) {
    const options = typeof f.value === "boolean" ? ["yes", "no"]
      : f.field === "segment" ? ["enterprise", "government", "community"] : null;
    if (options) {
      return (
        <select aria-label={`${LABELS[f.field]} value`} value={show(f.value)}
          onChange={(e) => setFilter(i, { value: typeof f.value === "boolean" ? e.target.value === "yes" : e.target.value })}>
          {options.map((o) => <option key={o}>{o}</option>)}
        </select>
      );
    }
    return (
      <input aria-label={`${LABELS[f.field]} value`} type="number" min={0} value={Number(f.value)}
        onChange={(e) => setFilter(i, { value: Number(e.target.value) })} />
    );
  }

  return (
    <main>
      <header>
        <h1>Network Prototype Bench</h1>
        <p>A product team asks a question about its fiber circuits. This turns it into a working prototype: a drafted
          spec, live results, acceptance checks and starter code. All customers and circuits are invented.</p>
      </header>

      <section>
        <h2>1. Business need</h2>
        <div className="row">
          {start?.samples.map((s) => (
            <button key={s.key} className={s.need === need ? "chip on" : "chip"}
              onClick={() => { setNeed(s.need); setExamples(s.examples); setSpec(undefined); setError(""); }}>
              {s.label}
            </button>
          ))}
        </div>
        <textarea aria-label="Business need" rows={3} maxLength={300} value={need}
          onChange={(e) => { setNeed(e.target.value); setExamples([]); setSpec(undefined); }} />
        <div className="row">
          <button className="primary" disabled={busy || need.trim().length < 8} onClick={() => draft(true)}>
            {busy ? "Drafting…" : "Draft prototype"}
          </button>
          <button disabled={busy || need.trim().length < 8} onClick={() => draft(false)}>Draft with rules only</button>
        </div>
        {error && <p className="bad" role="alert">{error}</p>}
      </section>

      {spec && (
        <section>
          <h2>2. Drafted spec</h2>
          <p className="muted">Drafted by <b>{author.by}</b>. {author.note && `${author.note.replace(/\.$/, "")}.`} Change any value and everything below re-runs.</p>
          {spec.filters.map((f, i) => (
            <div className="row filter" key={i}>
              <span>{LABELS[f.field]}</span>
              {typeof f.value === "number" ? (
                <select aria-label={`${LABELS[f.field]} comparison`} value={f.op}
                  onChange={(e) => setFilter(i, { op: e.target.value })}>
                  {Object.keys(OPS).filter((o) => o !== "eq").map((o) => <option key={o} value={o}>{OPS[o]}</option>)}
                </select>
              ) : <em>{OPS[f.op]}</em>}
              {valueInput(f, i)}
            </div>
          ))}
          {spec.filters.some((f) => f.field === "transfer_hours") && (
            <div className="row filter">
              <span>Data to move, TB</span>
              <input aria-label="Data to move, TB" type="number" min={1} max={1000} value={spec.volume_tb}
                onChange={(e) => setSpec({ ...spec, volume_tb: Number(e.target.value) })} />
            </div>
          )}
        </section>
      )}

      {result && spec && (
        <>
          <section>
            <h2>3. Working prototype</h2>
            <p>{result.rows.length} of {result.total} circuits match.</p>
            <div className="scroll">
              <table>
                <thead><tr>{result.columns.map((c) => <th key={c}>{LABELS[c]}</th>)}</tr></thead>
                <tbody>
                  {result.rows.map((r) => (
                    <tr key={String(r.id)}>{result.columns.map((c) => <td key={c}>{show(r[c])}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section>
            <h2>4. Acceptance checks</h2>
            <p className="muted">What the product owner expects, written before the draft. The draft cannot edit them.</p>
            <ul className="checks">
              {result.checks.map((c, i) => (
                <li key={`${c.id}-${i}`}>
                  <span className={c.passed ? "tag ok" : "tag no"}>{c.passed ? "pass" : "fail"}</span>
                  <span><b>{c.id}</b> {c.listed ? "must be listed" : "must not be listed"}{c.why && `: ${c.why}`}</span>
                  <button aria-label={`Remove check ${c.id}`} onClick={() => setExamples(examples.filter((_, j) => j !== i))}>×</button>
                </li>
              ))}
            </ul>
            <div className="row">
              <select aria-label="Circuit for a new check" value={pick} onChange={(e) => setPick(e.target.value)}>
                {start?.circuits.map((c) => <option key={c.id} value={c.id}>{c.id} {c.customer}</option>)}
              </select>
              <button onClick={() => setExamples([...examples, { id: pick, listed: true, why: "" }])}>Must be listed</button>
              <button onClick={() => setExamples([...examples, { id: pick, listed: false, why: "" }])}>Must not be listed</button>
            </div>
          </section>

          <section>
            <h2>5. Starter code</h2>
            <div className="row">
              {Object.keys(result.files).map((n) => (
                <button key={n} className={n === file ? "chip on" : "chip"} onClick={() => setFile(n)}>{n}</button>
              ))}
            </div>
            <pre>{result.files[file]}</pre>
          </section>

          <section>
            <h2>6. Publish as an API</h2>
            <button className="primary" disabled={!result.ready}
              onClick={() => api<{ url: string }>("/api/publish", { spec, examples }).then((p) => setUrl(p.url))
                .catch((e: Error) => setError(e.message))}>
              Publish prototype
            </button>
            {!result.ready && <p className="bad">{result.blocked_because}</p>}
            {url && <p>Live endpoint: <a href={url} target="_blank" rel="noreferrer">{url}</a></p>}
          </section>
        </>
      )}
    </main>
  );
}
