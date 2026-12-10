import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Any = any;
const session = (() => {
  const k = "loop-session";
  let s = localStorage.getItem(k);
  if (!s) localStorage.setItem(k, (s = Math.random().toString(36).slice(2)));
  return s;
})();

async function api(path: string, body?: object) {
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "content-type": "application/json", "x-session": session },
    body: body ? JSON.stringify(body) : undefined,
  });
  const d = await res.json();
  if (!res.ok) throw new Error(d.error ?? res.statusText);
  return d;
}

const pct = (x: number, d = 2) => `${(x * 100).toFixed(d)}%`;

function Brand({ meta }: { meta: Any }) {
  const b = meta.brand;
  return (
    <section className="brand">
      <h2>Brand context</h2>
      <p className="muted">What the agent knows. A line that states anything outside this is rejected.</p>
      <p><b>{b.name}</b>: {b.oneLine}</p>
      <h3>Facts</h3>
      <ul>{b.facts.map((f: string) => <li key={f}>{f}</li>)}</ul>
      <h3>Voice</h3>
      <ul>{b.voice.map((f: string) => <li key={f}>{f}</li>)}</ul>
      <h3>Customer quotes</h3>
      <ul>{b.proof.map((f: string) => <li key={f}>{f}</li>)}</ul>
      <h3>Footage</h3>
      <ul>{b.assets.map((a: Any) => <li key={a.id}>{a.label}</li>)}</ul>
      <h3>Never say</h3>
      <p className="muted">{b.banned.join(" · ")}</p>
    </section>
  );
}

function Trend({ rows, label }: { rows: Any[]; label: string }) {
  if (!rows.length) return <p className="muted">Run a batch to start the chart.</p>;
  const max = Math.max(...rows.map((r) => r.best)) * 1.15;
  const w = 64;
  return (
    <svg width={Math.max(260, rows.length * w + 40)} height={150} role="img" aria-label={`${label} by batch`}>
      {rows.map((r, i) => {
        const hm = (r.mean / max) * 110;
        const hb = (r.best / max) * 110;
        const x = 20 + i * w;
        return (
          <g key={r.round}>
            <rect x={x} y={125 - hb} width={22} height={hb} fill="#c9c6ee" />
            <rect x={x + 24} y={125 - hm} width={22} height={hm} fill="#2b2a8f" />
            <text x={x} y={140}>batch {r.round}</text>
            <text x={x} y={120 - hb}>{pct(r.mean)}</text>
          </g>
        );
      })}
    </svg>
  );
}

function App() {
  const [meta, setMeta] = useState<Any>(null);
  const [st, setSt] = useState<Any>(null);
  const [ch, setCh] = useState("paid_social");
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [useModel, setUseModel] = useState(true);

  useEffect(() => {
    api("/api/brand").then(setMeta);
    api("/api/state").then(setSt);
  }, []);

  const act = async (what: string, path: string, body: object) => {
    setBusy(what);
    setErr("");
    try {
      setSt(await api(path, body));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  if (!meta || !st) return <main><p>Loading…</p></main>;
  const c = meta.channels.find((x: Any) => x.id === ch);
  const m = meta.metric[ch];
  const batches = st.batches.filter((b: Any) => b.channel === ch);
  const open = batches.find((b: Any) => !b.results);
  const next = batches.length + 1;
  const lessons = st.lessons.filter((l: Any) => l.channel === ch);
  const proposed = lessons.filter((l: Any) => l.status === "proposed").length;
  const hook = (id: string) => meta.hooks.find((h: Any) => h.id === id)?.label ?? id;
  const asset = (id: string) => meta.brand.assets.find((a: Any) => a.id === id)?.label ?? id;

  return (
    <main>
      <h1>Ad creative learning loop</h1>
      <p className="muted">
        An agent writes three ads for a brand, the ads run against simulated performance, the agent reads its own results,
        proposes lessons, and a person approves what it may remember. The next batch is written from those lessons.
      </p>
      <div className="layout">
        <Brand meta={meta} />
        <div>
          <section>
            <div className="tabs">
              {meta.channels.map((x: Any) => (
                <button key={x.id} className={x.id === ch ? "on" : ""} onClick={() => setCh(x.id)}>{x.name}</button>
              ))}
            </div>
            <p className="muted">{c.field}, up to {c.limit} characters. {c.note}. Scored on {m.rate}.</p>
            <div className="steps">
              <button disabled={!!busy || !!open} onClick={() => act("write", "/api/write", { channel: ch, fast: !useModel })}>
                {busy === "write" ? "Writing…" : `1 · Write batch ${next}`}
              </button>
              <button disabled={!!busy || !open} onClick={() => act("run", "/api/run", { channel: ch })}>
                {busy === "run" ? "Running…" : "2 · Run it for a week (simulated)"}
              </button>
              <span className="muted">3 · Review lessons below{proposed ? ` (${proposed} waiting)` : ""}</span>
              <button className="ghost" disabled={!!busy} onClick={() => act("auto", "/api/auto", { channel: ch })}>
                {busy === "auto" ? "Running…" : "Fast: 3 rounds, approve all"}
              </button>
              <button className="ghost" disabled={!!busy} onClick={() => act("reset", "/api/reset", {})}>Start over</button>
            </div>
            <label className="row muted">
              <input type="checkbox" style={{ flex: 0, minWidth: 0 }} checked={useModel} onChange={(e) => setUseModel(e.target.checked)} />
              Use the language model for the words ({st.modelConfigured ? "a small free CPU model, about 20 seconds" : "not configured here, template writer runs instead"})
            </label>
            {err && <p className="out bad">{err}</p>}
          </section>

          <section>
            <h2>{m.rate} by batch</h2>
            <p className="muted">Dark bar: batch average. Light bar: best ad in the batch.</p>
            <Trend rows={st.trend[ch]} label={m.rate} />
          </section>

          <section>
            <h2>Lessons the agent may remember</h2>
            <p className="muted">Code proposes a lesson only when at least 2 ads sit on each side and every ad in the group lands on the same side of the others' median. Only approved lessons reach the next batch.</p>
            {!lessons.length && <p className="muted">None yet.</p>}
            {lessons.map((l: Any) => (
              <div key={l.id} className={`lesson ${l.status}`}>
                <span><span className="badge">{l.status}</span> {l.text}</span>
                {l.status === "proposed" && (
                  <span className="row" style={{ marginTop: 0, flexWrap: "nowrap" }}>
                    <button disabled={!!busy} onClick={() => act("review", "/api/review", { id: l.id, status: "approved" })}>Approve</button>
                    <button className="ghost" disabled={!!busy} onClick={() => act("review", "/api/review", { id: l.id, status: "rejected" })}>Reject</button>
                  </span>
                )}
              </div>
            ))}
          </section>

          {[...batches].reverse().map((b: Any) => {
            const best = b.results ? b.results.reduce((a: Any, r: Any) => (r.rate > a.rate ? r : a)).variantId : null;
            return (
              <section key={b.round}>
                <h2>Batch {b.round} {b.results ? "" : "· written, not run yet"}</h2>
                <p className="muted">
                  {b.model ? `Words by ${b.model.label}${b.model.tier ? ` (${b.model.tier} tier)` : ""}; plan and checks by code.` : "Words by the template writer; plan and checks by code."}
                </p>
                <div className="cards">
                  {b.variants.map((v: Any, i: number) => {
                    const r = b.results?.[i];
                    return (
                      <div key={v.id} className={`card ${v.id === best ? "best" : ""}`}>
                        <div><span className="badge">{hook(v.hook)}</span> <span className="muted">{b.slots[i].why}</span></div>
                        <div className="line">{v.text}</div>
                        <div className="muted">Clip: {asset(v.asset)}</div>
                        <div className="muted">{v.writer === "model" ? "Written by the model" : `Template writer${v.note ? ` (${v.note})` : ""}`}</div>
                        {r && (
                          <div className="kv" style={{ marginTop: 6 }}>
                            <span>Impressions</span><b>{r.impressions.toLocaleString()}</b>
                            <span>{m.outcome}</span><b>{r.outcomes.toLocaleString()}</b>
                            <span>{m.rate}</span><b>{pct(r.rate, ch === "paid_social" ? 3 : 1)}</b>
                            {r.spend > 0 && (<><span>Cost per purchase</span><b>{r.costPerOutcome == null ? "none sold" : `$${r.costPerOutcome.toFixed(2)}`}</b></>)}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>
            );
          })}

          <section className="log">
            <h2>Agent log</h2>
            <p className="muted">Every step the agent took, newest last. Click a step with a prompt to see exactly what the model was sent and what it said.</p>
            <ul>
              {st.log.map((e: Any, i: number) => (
                <li key={i}>
                  <span className="tag">{e.step}</span>
                  {e.detail ? (
                    <details style={{ display: "inline" }}><summary style={{ display: "inline", cursor: "pointer" }}>{e.text}</summary><pre>{e.detail}</pre></details>
                  ) : e.text}
                </li>
              ))}
            </ul>
          </section>
          <p className="muted">All brands, people and numbers here are made up. Performance comes from a hidden simulator the agent never reads; see the README.</p>
        </div>
      </div>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
