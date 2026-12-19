import { useEffect, useState } from "react";
import { ok } from "../api";
import { useApp } from "../ctx";
import { Btn, Card, Code } from "../ui";

interface Metrics {
  steps: { step: string; kind: string; n: number; p50: number; p95: number; max: number }[]; outcomes: Record<string, number>; human_actions: Record<string, number>;
  model_calls: { purpose: string; calls: number; ok: number; accepted: number; avg_ms: number }[]; model_configured: boolean; queries: { sql: string; ms: number; rows: number }[];
  breaker: Record<string, number>; chaos: Record<string, string>; recent_runs: { id: number; case_id: string; tenant: string; outcome: string; at: string }[];
}
interface Ev {
  mapping: { total: number; auto: number; unsafe: number; review: number; over_review: number; precision: number; coverage: number; unsafe_rate: number; rows: { label: string; section: string; expected: string | null; got: string | null; status: string; verdict: string; known_gap: boolean }[] };
  tieout: { cases: number; detected: number; detection_rate: number; fixable: number; fixed: number; false_alarms_on_clean: number; rows: { company: string; fault: string; line: string; detected: boolean; fix_found: boolean | null }[] };
  gate: { unsafe_rate_max: number; detection_min: number; false_alarms_max: number; pass: boolean }; ms: number;
}

export default function Engineering() {
  const { boot, setBoot, mark, reload, toast, busy, setBusy } = useApp();
  const [m, setM] = useState<Metrics | null>(null);
  const [ev, setEv] = useState<Ev | null>(null);
  const [all, setAll] = useState(false);
  const load = async () => setM(await ok<Metrics>("GET", "/metrics"));
  useEffect(() => { load(); }, []);

  const chaos = async (vendor: string, mode: string) => {
    const r = await ok<{ chaos: Record<string, string> }>("POST", "/chaos", { vendor, mode });
    setBoot({ ...boot, chaos: r.chaos });
    await load();
  };
  const runAll = async () => {
    setBusy("rerun");
    try {
      const list = await ok<{ id: string }[]>("GET", "/cases");
      for (const c of list) await ok("POST", `/cases/${c.id}/run`);
      await reload(); await load(); toast("All cases re-ran with the vendor settings above.");
    } catch (e) { toast(String(e)); }
    setBusy("");
  };
  const runEval = async () => { setBusy("eval"); setEv(await ok<Ev>("POST", "/eval/run")); mark("w7"); setBusy(""); };
  const bad = (r: Ev["mapping"]["rows"][number]) => r.verdict.startsWith("AUTO");

  return (
    <>
      <div className="two">
        <Card title="Break a vendor" aside={<small>fail-closed, retries, circuit breaker</small>}>
          <p className="hint">Registry and screening are vendor adapters with three tries and a breaker. Turn one off, re-run the cases, and open a Trace: a case that cannot be screened is held, never cleared.</p>
          {["registry", "screening"].map((v) => (
            <div className="vendor" key={v}>
              <b>{v}</b>
              <span className={`chip sm ${boot.chaos[v] === "ok" ? "good" : "bad"}`}>{boot.chaos[v] === "ok" ? "answering" : "timing out"}</span>
              <small>breaker failures: {m?.breaker[v] ?? 0}</small>
              <Btn kind="sm" onClick={() => chaos(v, boot.chaos[v] === "ok" ? "fail" : "ok")} testid={`chaos-${v}`}>{boot.chaos[v] === "ok" ? "Make it time out" : "Restore it"}</Btn>
            </div>
          ))}
          <Btn onClick={runAll} disabled={busy === "rerun"} testid="rerun-all">Re-run all cases now</Btn>
        </Card>
        <Card title="Cases by recommendation" aside={<small>from SQL</small>}>
          <div className="bars">
            {["cleared", "refer", "hold", "reject"].map((k) => <div key={k} className="bar-row"><span>{k}</span><span className="bar"><i className={k} style={{ width: `${((m?.outcomes[k] ?? 0) / Math.max(1, Object.values(m?.outcomes ?? {}).reduce((a, b) => a + b, 0))) * 100}%` }} /></span><b>{m?.outcomes[k] ?? 0}</b></div>)}
          </div>
          <p className="hint">Analyst actions so far: {Object.entries(m?.human_actions ?? {}).map(([k, v]) => `${v} ${k}`).join(", ") || "none"}. Model calls: {m?.model_calls.length ? m.model_calls.map((c) => `${c.purpose} ${c.calls} (${c.accepted} accepted, ${c.avg_ms} ms avg)`).join("; ") : m?.model_configured ? "none yet" : "no model gateway configured on this server"}.</p>
        </Card>
      </div>

      <Card title="Step latency" aside={<Btn kind="sm" onClick={load}>Refresh</Btn>}>
        <div className="scroll"><table className="tbl"><thead><tr><th>Step</th><th>Kind</th><th className="num">Calls</th><th className="num">p50 ms</th><th className="num">p95 ms</th><th className="num">max ms</th></tr></thead>
          <tbody>{m?.steps.map((s) => <tr key={s.step + s.kind}><td>{s.step}</td><td>{s.kind === "compute" ? "measured here" : "vendor, simulated"}</td><td className="num">{s.n}</td><td className="num">{s.p50}</td><td className="num">{s.p95}</td><td className="num">{s.max}</td></tr>)}</tbody></table></div>
        <details><summary>The queries behind these panels</summary>
          {m?.queries.map((q, i) => <div key={i}><Code>{q.sql}</Code><small>{q.rows} rows{q.ms ? `, ${q.ms} ms` : ""}</small></div>)}
        </details>
      </Card>

      <Card title="Extraction eval and release gate" aside={<Btn kind="primary" onClick={runEval} disabled={busy === "eval"} testid="run-eval">{busy === "eval" ? "Running..." : "Run the eval"}</Btn>}>
        <p className="hint">A labelled set run against the mapper and the tie-out checks. A change to either must pass this gate before it ships. The set is small and was written by the author: it finds regressions, it is not a benchmark.</p>
        {ev && (
          <div data-testid="eval">
            <div className={`gate ${ev.gate.pass ? "pass" : "fail"}`}>Gate: {ev.gate.pass ? "PASS" : "FAIL"} <small>unsafe auto-accepts at most {(ev.gate.unsafe_rate_max * 100).toFixed(0)}% · tie-out detection at least {(ev.gate.detection_min * 100).toFixed(0)}% · false alarms on clean files {ev.gate.false_alarms_max} · ran in {ev.ms} ms</small></div>
            <div className="kpis">
              <div className="kpi"><small>Labels tried</small><b>{ev.mapping.total}</b><span>{ev.mapping.auto} auto, {ev.mapping.review} to a person</span></div>
              <div className={`kpi ${ev.mapping.unsafe === 0 ? "good" : "warn"}`}><small>Unsafe auto-accepts</small><b>{ev.mapping.unsafe}</b><span>{(ev.mapping.unsafe_rate * 100).toFixed(1)}% of auto</span></div>
              <div className="kpi"><small>Needlessly sent to a person</small><b>{ev.mapping.over_review}</b><span>cost, not risk</span></div>
              <div className="kpi good"><small>Faults detected</small><b>{ev.tieout.detected}/{ev.tieout.cases}</b><span>{ev.tieout.false_alarms_on_clean} false alarms</span></div>
              <div className="kpi"><small>Keying errors fixed</small><b>{ev.tieout.fixed}/{ev.tieout.fixable}</b><span>correct value suggested</span></div>
            </div>
            <label className="toggle"><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /><span>Show every label (otherwise only the ones that were not plain successes)</span></label>
            <div className="scroll tall"><table className="tbl"><thead><tr><th>Printed label</th><th>Section</th><th>Truth</th><th>Mapper</th><th>Verdict</th></tr></thead>
              <tbody>{ev.mapping.rows.filter((r) => all || r.verdict !== "auto, correct").map((r, i) => <tr key={i} className={bad(r) ? "badrow" : ""}><td>{r.label}</td><td>{r.section || "total"}</td><td>{r.expected ?? "a person"}</td><td>{r.got ?? "none"} ({r.status})</td><td>{r.verdict}{r.known_gap && <b> · known gap, listed on purpose</b>}</td></tr>)}</tbody></table></div>
            <h4>Injected faults</h4>
            <div className="scroll tall"><table className="tbl"><thead><tr><th>Company</th><th>Fault</th><th>Line</th><th>Detected</th><th>Right value suggested</th></tr></thead>
              <tbody>{ev.tieout.rows.map((r, i) => <tr key={i}><td>{r.company}</td><td>{r.fault}</td><td>{r.line}</td><td>{r.detected ? "yes" : "NO"}</td><td>{r.fix_found === null ? "not applicable" : r.fix_found ? "yes" : "no (several candidates)"}</td></tr>)}</tbody></table></div>
          </div>
        )}
      </Card>
    </>
  );
}
