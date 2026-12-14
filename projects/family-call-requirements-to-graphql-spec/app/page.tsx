"use client";

import { useEffect, useState } from "react";
import { SAMPLES } from "@/lib/samples";
import type { Analysis } from "@/lib/analyze";
import type { EvalReport } from "@/lib/eval";

type Scen = Pick<Analysis, "sdl" | "scenarios" | "reference">;

export default function Page() {
  const [text, setText] = useState(SAMPLES[0].text);
  const [note, setNote] = useState(SAMPLES[0].note);
  const [useModel, setUseModel] = useState(true);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [a, setA] = useState<Analysis | null>(null);
  const [view, setView] = useState<Scen | null>(null);
  const [enabled, setEnabled] = useState<string[]>([]);
  const [ev, setEv] = useState<EvalReport | null>(null);

  useEffect(() => {
    fetch("/api/eval").then((r) => r.json()).then(setEv).catch(() => {});
  }, []);

  async function run() {
    setBusy(true);
    setErr(null);
    try {
      const r = await fetch("/api/analyze", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ text, useModel }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error ?? `HTTP ${r.status}`);
      setA(d);
      setView(d);
      setEnabled(d.rules.filter((x: Analysis["rules"][number]) => x.enabled).map((x: Analysis["rules"][number]) => x.id));
    } catch (e) {
      setErr(e instanceof Error ? e.message : "request failed");
    } finally {
      setBusy(false);
    }
  }

  async function toggle(id: string) {
    const next = enabled.includes(id) ? enabled.filter((x) => x !== id) : [...enabled, id];
    setEnabled(next);
    const r = await fetch("/api/scenarios", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ enabled: next }),
    });
    setView(await r.json());
  }

  const gaps = view?.scenarios.filter((s) => s.verdict === "gap").length ?? 0;

  return (
    <main>
      <h1>Family call requirements to GraphQL spec</h1>
      <p className="muted">
        Requirements for free family video calls from a correctional facility go in. Out come the rules the text states, a generated GraphQL schema, and end-to-end
        attack scenarios that show which behaviours the requirement leaves open.
      </p>

      <h2>1. Requirement</h2>
      <div className="row">
        {SAMPLES.map((s) => (
          <button key={s.id} onClick={() => { setText(s.text); setNote(s.note); setA(null); setView(null); }}>
            {s.title}
          </button>
        ))}
      </div>
      <textarea aria-label="requirement" value={text} onChange={(e) => setText(e.target.value)} />
      <div className="note">{note}</div>
      <div className="row">
        <button className="primary" onClick={run} disabled={busy}>{busy ? "Analyzing…" : "Analyze"}</button>
        <label>
          <input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} /> use the shared model gateway (off = keyword rules only)
        </label>
      </div>
      {err && <p className="bad">{err}</p>}

      {a && view && (
        <>
          <div className="note" data-testid="provider">
            {a.provider.kind === "model" ? "Model answer" : "Deterministic result"}: {a.provider.label}
            {a.provider.kind === "model" && a.provider.tier !== "free" && " (small model, not a frontier model)"}
          </div>

          <h2>2. Rules found</h2>
          <table data-testid="rules">
            <thead><tr><th>Enforce</th><th>Rule</th><th>Found by</th><th>Evidence in the text</th></tr></thead>
            <tbody>
              {a.rules.map((r) => (
                <tr key={r.id}>
                  <td><input type="checkbox" aria-label={`enforce ${r.id}`} checked={enabled.includes(r.id)} onChange={() => toggle(r.id)} /></td>
                  <td><b>{r.id}</b> {r.name}<br /><span className="muted">{r.statement}</span></td>
                  <td>{r.source === "model" ? "model only: tick to accept" : r.source ?? "not found"}</td>
                  <td className="muted">{r.evidence ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <h2>3. Spec summary</h2>
          <p data-testid="summary">{a.summary} <span className="muted">({a.summarySource === "model" ? "written by the model" : "template from the enforced rules: no model summary"})</span></p>

          <h2>4. Generated GraphQL schema</h2>
          <pre data-testid="sdl">{view.sdl}</pre>
          <p className="muted">Live sandbox of this schema: POST /api/graphql?rules={enabled.join(",")} with {`{"query": "…"}`}.</p>

          <h2>5. End-to-end attack scenarios <span className={gaps ? "bad" : "ok"}>({gaps} gap{gaps === 1 ? "" : "s"})</span></h2>
          <table data-testid="scenarios">
            <thead><tr><th>Rule</th><th>Attack</th><th>Result</th></tr></thead>
            <tbody>
              {view.scenarios.map((s) => (
                <tr key={s.rule}>
                  <td>{s.rule} {s.ruleName}</td>
                  <td>{s.title}</td>
                  <td><span className={s.verdict === "enforced" ? "ok" : "bad"}>{s.verdict === "enforced" ? "ENFORCED" : "GAP"}</span><br /><span className="muted">{s.detail}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
          <p data-testid="reference">
            Reference flow (grant minutes, book, approve, connect):{" "}
            <span className={view.reference.ok ? "ok" : "bad"}>{view.reference.ok ? "balances correct" : "balances wrong or a step failed"}</span>{" "}
            · program cost ${(view.reference.programCents / 100).toFixed(2)} · billed to family ${(view.reference.familyCents / 100).toFixed(2)} · minutes left {view.reference.minutesLeft}
            {view.reference.steps.filter((s) => s.error).map((s) => <span key={s.name} className="bad"> · {s.name}: {s.error}</span>)}
          </p>
        </>
      )}

      <h2>6. Eval of the keyword baseline</h2>
      {ev ? (
        <>
          <table data-testid="eval">
            <thead><tr><th>Rule</th><th>Precision</th><th>Recall</th><th>TP / FP / FN</th></tr></thead>
            <tbody>
              {ev.perRule.map((c) => (
                <tr key={c.rule}><td>{c.rule}</td><td>{c.precision}</td><td>{c.recall}</td><td>{c.tp} / {c.fp} / {c.fn}</td></tr>
              ))}
              <tr><td><b>macro</b></td><td>{ev.macroPrecision}</td><td>{ev.macroRecall}</td><td>{ev.n} sentences</td></tr>
            </tbody>
          </table>
          <p className={ev.gate.pass ? "ok" : "bad"}>Regression gate (precision ≥ {ev.gate.minPrecision}, recall ≥ {ev.gate.minRecall}): {ev.gate.pass ? "PASS" : "FAIL"}</p>
          <p className="muted">Recall is the point of the model: it should find the sentences the keywords miss. Model-only rules are never enforced until you tick them.</p>
        </>
      ) : <p className="muted">loading…</p>}
      <p className="muted">Technical details: see the project README.</p>
      <p className="free-model-note" style={{maxWidth:960,margin:"24px auto",padding:"0 16px",fontSize:12,lineHeight:1.5,opacity:0.75,textAlign:"center"}}>AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.</p>
    </main>
  );
}
