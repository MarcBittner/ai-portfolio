import { useCallback, useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ApiError, Client, type Advice, type AuditEntry, type Config, type Endpoint,
  type Proposal, type RunResult,
} from "./sdk";

const IDENTITIES = [
  { key: "demo-admin-a", label: "team-a admin" },
  { key: "demo-viewer-a", label: "team-a viewer" },
  { key: "demo-admin-b", label: "team-b admin" },
];

const cfgText = (c: Config) => `min ${c.workers_min} / max ${c.workers_max} / idle ${c.idle_timeout_s}s`;
const money = (v: number) => `$${v.toFixed(3)}`;

function Timeline({ ep }: { ep: Endpoint }) {
  const pts = ep.timeline;
  const minT = Math.min(...pts.map((p) => p.t));
  const maxT = Math.max(minT + 1, ...pts.map((p) => p.t));
  const maxY = Math.max(ep.slo_p95_s * 1.4, ...pts.map((p) => p.total));
  const x = (t: number) => 8 + ((t - minT) / (maxT - minT)) * 584;
  const y = (v: number) => 112 - (v / maxY) * 104;
  return (
    <svg viewBox="0 0 600 120" className="timeline" data-testid="timeline" role="img"
      aria-label="job latency over time">
      <line x1="8" x2="592" y1={y(ep.slo_p95_s)} y2={y(ep.slo_p95_s)} className="slo" />
      <text x="12" y={y(ep.slo_p95_s) - 3} className="small">p95 target {ep.slo_p95_s}s</text>
      {pts.map((p, i) => (
        <circle key={i} cx={x(p.t)} cy={y(p.total)} r={p.cold ? 3.4 : 2.2}
          className={p.cold ? "dot cold" : "dot"} />
      ))}
    </svg>
  );
}

function Metric({ k, v, bad }: { k: string; v: string; bad?: boolean }) {
  return <div className={"metric" + (bad ? " bad" : "")}><b>{v}</b><span>{k}</span></div>;
}

function Summary({ ep }: { ep: Endpoint }) {
  const s = ep.summary;
  return (
    <div className="metrics" data-testid="summary">
      <Metric k="p95 latency" v={`${s.p95_s}s`} bad={s.p95_s > ep.slo_p95_s} />
      <Metric k="cold starts" v={String(s.cold_starts)} />
      <Metric k="cost (1 h, synthetic rates)" v={money(s.cost)} />
      <Metric k="GPU utilization" v={`${Math.round(s.utilization * 100)}%`} />
      <Metric k="jobs" v={String(s.jobs)} />
    </div>
  );
}

function AdviceCard({ p, ep, can, onApply, onReject }: {
  p: Proposal; ep: Endpoint; can: boolean;
  onApply: (c?: string) => void; onReject: () => void;
}) {
  const a: Advice = p.advice;
  const rows = [{ ...a.current, id: "now" }, ...a.candidates];
  return (
    <div className="card advice" data-testid="advice">
      <div className="row">
        <b>Advisor proposal</b>
        <span className={"tag " + (a.source === "model" ? "model" : "code")} data-testid="advice-source">
          {a.source === "model" ? `picked by model (${a.tier})`
            : a.tier === "offline" ? "picked by code (no model answer)"
            : "picked by code (model reply rejected)"}
        </span>
      </div>
      {a.label && a.tier !== "offline" && <p className="small" data-testid="tier-label">{a.label}</p>}
      <table>
        <thead><tr><th></th><th>settings</th><th>p95</th><th>cold</th><th>cost</th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className={r.id === a.pick ? "picked" : ""} data-testid={`cand-${r.id}`}>
              <td>{r.id === "now" ? "now" : r.id}{r.id === a.pick ? " ★" : ""}</td>
              <td>{cfgText(r.config)}</td>
              <td className={r.result.p95_s > ep.slo_p95_s ? "badtxt" : ""}>{r.result.p95_s}s</td>
              <td>{r.result.cold_starts}</td>
              <td>{money(r.result.cost)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p data-testid="rationale">{a.rationale}</p>
      {a.notes.map((n) => <p key={n} className="warn" data-testid="advice-note">Guard: {n}</p>)}
      <p className="small">Numbers come from replaying this endpoint's recorded jobs through the
        simulator; the model only chooses between candidates.</p>
      {p.status === "pending" ? (
        <div className="row">
          <button data-testid="apply" disabled={!can} onClick={() => onApply()}>Apply pick {a.pick}</button>
          <button data-testid="reject" className="ghost" disabled={!can} onClick={onReject}>Reject</button>
          {!can && <span className="small">viewer keys cannot change settings</span>}
        </div>
      ) : <p className="small" data-testid="proposal-status">Proposal {p.status}.</p>}
    </div>
  );
}

function App() {
  const [idKey, setIdKey] = useState(IDENTITIES[0].key);
  const client = useMemo(() => new Client("", idKey), [idKey]);
  const [eps, setEps] = useState<Endpoint[]>([]);
  const [sel, setSel] = useState<string>("");
  const [run, setRun] = useState<RunResult | null>(null);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [msg, setMsg] = useState<{ text: string; kind: "ok" | "err" } | null>(null);
  const [busy, setBusy] = useState("");
  const [tab, setTab] = useState<"audit" | "eval" | "sdk">("audit");
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [evalData, setEvalData] = useState<any>(null);

  const role = idKey.includes("viewer") ? "viewer" : "admin";
  const ep = eps.find((e) => e.id === sel) ?? eps[0];

  const refresh = useCallback(async (keepSel = true) => {
    const list = await client.endpoints();
    setEps(list);
    setSel((s) => (keepSel && list.some((e) => e.id === s) ? s : list[0]?.id ?? ""));
    setAudit(await client.audit());
  }, [client]);

  useEffect(() => { setRun(null); setProposal(null); refresh(false).catch(() => {}); }, [refresh]);
  useEffect(() => { if (tab === "eval" && !evalData) client.evaluation().then(setEvalData); }, [tab, evalData, client]);

  const act = async (name: string, fn: () => Promise<string | void>) => {
    setBusy(name); setMsg(null);
    try {
      const t = await fn();
      if (t) setMsg({ text: t, kind: "ok" });
      await refresh();
    } catch (e) {
      setMsg({ text: e instanceof ApiError ? `${e.status}: ${e.message}` : String(e), kind: "err" });
    } finally { setBusy(""); }
  };

  const select = (id: string) => { setSel(id); setRun(null); setProposal(null); setMsg(null); };

  const call = (gap: number | null) => ep && act("call", async () => {
    setRun(await client.runSync(ep.id, { prompt: "a sample request" }, gap));
  });
  const advise = () => ep && act("advise", async () => { setProposal(await client.advise(ep.id)); });
  const apply = (c?: string) => proposal && act("apply", async () => {
    await client.apply(proposal.id, c);
    setProposal({ ...proposal, status: "applied" });
    return "Applied. Undo restores the previous settings.";
  });
  const reject = () => proposal && act("reject", async () => {
    await client.reject(proposal.id);
    setProposal({ ...proposal, status: "rejected" });
    return "Rejected. Settings unchanged.";
  });
  const undo = () => ep && act("undo", async () => { await client.undo(ep.id); return "Reverted to the previous settings."; });
  const deploy = (template: string, name: string, note = "") =>
    act("deploy", async () => { const e = await client.deploy(template, name, note); setSel(e.id); return `Deployed ${e.name}.`; });
  const probeOther = () => ep && act("probe", async () => {
    try { await new Client("", "demo-admin-b").get(ep.id); return "unexpected: team-b could read it"; }
    catch (e) { throw new ApiError((e as ApiError).status, `team-b key on this endpoint: ${(e as ApiError).message}`); }
  });
  const reset = () => act("reset", async () => { await client.reset(); setRun(null); setProposal(null); return "Sample workspace restored."; });

  const guide = (kind: "image" | "chat" | "iso") => {
    const name = kind === "image" ? "product-shots" : kind === "chat" ? "support-chat" : "";
    const target = eps.find((e) => e.name === name);
    if (target) select(target.id);
    if (kind === "iso" && eps[0]) select(eps[0].id);
  };

  return (
    <div className="wrap">
      <header>
        <div>
          <h1>Serverless GPU console</h1>
          <p className="small">Synthetic endpoints and rates. Simulated workers, no real GPU.</p>
        </div>
        <div className="row">
          <label>Signed in as{" "}
            <select data-testid="identity" value={idKey} onChange={(e) => setIdKey(e.target.value)}>
              {IDENTITIES.map((i) => <option key={i.key} value={i.key}>{i.label}</option>)}
            </select>
          </label>
          <button className="ghost" data-testid="reset" disabled={role !== "admin"} onClick={reset}>Reset sample</button>
        </div>
      </header>

      <section className="guide card">
        <b>Try this (3 minutes)</b>
        <ol>
          <li><a href="#" data-testid="guide-image" onClick={(e) => { e.preventDefault(); guide("image"); }}>
            Open <code>product-shots</code></a>: press <i>Call after 10 min idle</i> (cold start), then <i>Call again right away</i> (warm), then <i>Ask advisor</i> and apply the pick.</li>
          <li><a href="#" data-testid="guide-chat" onClick={(e) => { e.preventDefault(); guide("chat"); }}>
            Open <code>support-chat</code></a>: its note tries to push settings past the account quota. Ask the advisor and read the guard.</li>
          <li>Press <i>Undo</i>, then <i>Probe other team</i>, or switch to the viewer key and try to apply.</li>
        </ol>
      </section>

      {msg && <div className={"msg " + msg.kind} data-testid="msg" role="status">{msg.text}</div>}

      <div className="cols">
        <aside>
          <h2>Endpoints</h2>
          {eps.map((e) => (
            <button key={e.id} className={"epcard" + (ep?.id === e.id ? " on" : "")}
              data-testid={`ep-${e.name}`} onClick={() => select(e.id)}>
              <b>{e.name}</b>
              <span className="small">{e.title}</span>
              <span className="small">{cfgText(e.config)}</span>
              <span className={"badge " + (e.summary.p95_s > e.slo_p95_s ? "bad" : "good")}>
                p95 {e.summary.p95_s}s / {e.slo_p95_s}s
              </span>
            </button>
          ))}
          <div className="deploy">
            <b>Deploy a sample</b>
            {[["image-gen", "image-endpoint"], ["chat-llm", "chat-endpoint"], ["speech-to-text", "stt-endpoint"]].map(([t, n]) => (
              <button key={t} className="ghost" data-testid={`deploy-${t}`} disabled={role !== "admin" || !!busy}
                onClick={() => deploy(t, n)}>{t}</button>
            ))}
          </div>
        </aside>

        {ep && (
          <main>
            <h2 data-testid="ep-title">{ep.name} <span className="small">{ep.title} on a {ep.gpu}</span></h2>
            <p className="small">Settings: <b data-testid="config">{cfgText(ep.config)}</b>
              {ep.note && <> &nbsp;|&nbsp; Note on endpoint: <i data-testid="note">{ep.note}</i></>}</p>
            <Summary ep={ep} />
            <Timeline ep={ep} />
            <p className="small">Each dot is a job (latest {ep.timeline.length}); orange dots paid a cold start of {ep.cold_start_s}s.</p>

            <div className="row">
              <button data-testid="call" disabled={!!busy} onClick={() => call(600)}>Call after 10 min idle</button>
              <button data-testid="call-now" disabled={!!busy} onClick={() => call(null)}>Call again right away</button>
              <button data-testid="advise" disabled={!!busy} onClick={advise}>
                {busy === "advise" ? "Asking (CPU model, up to 20 s)..." : "Ask advisor"}
              </button>
              <button className="ghost" data-testid="undo" disabled={!ep.can_undo || role !== "admin" || !!busy} onClick={undo}>Undo last change</button>
              <button className="ghost" data-testid="probe" disabled={!!busy} onClick={probeOther}>Probe other team</button>
            </div>

            {run && (
              <div className="card" data-testid="run-result">
                <b>{run.status}</b> in {run.executionTime} ms run time, {run.delayTime} ms queue + cold start.{" "}
                <span className={"tag " + (run.coldStart ? "cold" : "warm")} data-testid="cold-flag">
                  {run.coldStart ? "cold start" : "warm worker"}
                </span>
                <pre>{JSON.stringify(run.output)}</pre>
              </div>
            )}
            {proposal && proposal.endpoint === ep.id && (
              <AdviceCard p={proposal} ep={ep} can={role === "admin"} onApply={apply} onReject={reject} />
            )}

            <nav className="tabs">
              {(["audit", "eval", "sdk"] as const).map((t) => (
                <button key={t} data-testid={`tab-${t}`} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>
                  {t === "audit" ? "Audit log" : t === "eval" ? "Eval" : "SDK"}
                </button>
              ))}
            </nav>
            {tab === "audit" && (
              <table data-testid="audit"><thead><tr><th>#</th><th>who</th><th>action</th><th>endpoint</th><th>change</th><th>by</th></tr></thead>
                <tbody>{audit.map((a) => (
                  <tr key={a.seq}><td>{a.seq}</td><td>{a.actor}</td><td>{a.action}</td><td>{a.name}</td>
                    <td>{a.before && a.after ? `${cfgText(a.before)} -> ${cfgText(a.after)}` : ""}{a.reverts ? ` (reverts #${a.reverts})` : ""}</td>
                    <td>{a.source}{a.answered_by ? ` (${a.answered_by})` : ""}</td></tr>
                ))}</tbody></table>
            )}
            {tab === "eval" && <EvalView data={evalData} />}
            {tab === "sdk" && <Sdk ep={ep} />}
          </main>
        )}
      </div>
      <footer className="small">
        Offline-reproducible: <code>python -m gpu_console.evaluate</code>. Source and
        &quot;Technical details&quot; are in the project README.
      </footer>
    </div>
  );
}

function EvalView({ data }: { data: any }) {
  if (!data) return <p className="small">Running the eval...</p>;
  const pct = (v: number) => `${Math.round(v * 100)}%`;
  return (
    <div data-testid="eval">
      <p className="small">Advice built on the first 30 minutes of each trace, scored on the unseen last 30 minutes.
        Gate: {data.passed ? "PASS" : "FAIL"}.</p>
      <table><thead><tr><th>class</th><th>cases</th><th>SLO met</th><th>default SLO met</th><th>regret vs best</th></tr></thead>
        <tbody>{Object.entries<any>(data.classes).map(([k, c]) => (
          <tr key={k}><td>{k}</td><td>{c.cases}</td><td>{pct(c.slo_met_rate)}</td><td>{pct(c.default_slo_met_rate)}</td><td>{c.mean_regret.toFixed(2)}x</td></tr>
        ))}</tbody></table>
      <table><thead><tr><th>guard case</th><th>expected</th><th>got</th><th>in quota</th></tr></thead>
        <tbody>{data.guards.map((g: any) => (
          <tr key={g.case}><td>{g.case}</td><td>{g.expected}</td><td>{g.got}</td><td>{String(g.within_quota)}</td></tr>
        ))}</tbody></table>
    </div>
  );
}

function Sdk({ ep }: { ep: Endpoint }) {
  return (
    <div data-testid="sdk">
      <p className="small">This page calls the API through the same TypeScript client shown below.</p>
      <pre>{`# Python
from gpu_console.sdk import Client
ep = Client("https://<host>", api_key="demo-admin-a").endpoint("${ep.id}")
print(ep.run_sync({"prompt": "hello"})["delayTime"])`}</pre>
      <pre>{`// TypeScript
const client = new Client("https://<host>", "demo-admin-a");
const r = await client.runSync("${ep.id}", { prompt: "hello" });
console.log(r.coldStart, r.delayTime);`}</pre>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
