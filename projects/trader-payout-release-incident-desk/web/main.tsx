import { useCallback, useEffect, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { call } from "./api.ts";

const money = (c: number) => `$${(c / 100).toFixed(2)}`;
const Json = ({ v }: { v: unknown }) => <pre>{v === undefined ? "" : JSON.stringify(v, null, 2)}</pre>;

type State = { metrics: any; release: any; incidents: any; checks: any[]; logs: any[]; accounts: any[] };

async function load(): Promise<State> {
  const [metrics, release, incidents, checks, logs, accounts] = await Promise.all(
    ["/api/metrics", "/api/release", "/api/incidents", "/api/checks", "/api/logs", "/api/accounts"].map((p) => call("GET", p)),
  );
  return { metrics: metrics.body, release: release.body, incidents: incidents.body, checks: checks.body, logs: logs.body, accounts: accounts.body };
}

function Status({ s }: { s: State }) {
  const m = s.metrics;
  const page = s.incidents.incident && s.incidents.incident.status !== "resolved";
  return (
    <div className="card" id="status">
      <h2>Live state</h2>
      <table>
        <tbody>
          <tr><td>Stable build</td><td><b>{s.release.stable}</b>{s.release.candidate && <> · canary <b>{s.release.candidate.build}</b> at {s.release.candidate.percent}%{s.release.candidate.defect ? " (defective)" : ""}</>}</td></tr>
          <tr><td>Delivery success</td><td className={m.deliverySuccessRatio >= m.sloTarget ? "ok" : "bad"}>{(m.deliverySuccessRatio * 100).toFixed(1)}% vs {(m.sloTarget * 100).toFixed(0)}% objective · burn rate {m.burnRate}</td></tr>
          <tr><td>By build</td><td>{Object.entries(m.byBuild).map(([b, v]: any) => `${b}: ${v.ok} ok, ${v.fail} failed`).join(" · ") || "no deliveries yet"}</td></tr>
          <tr><td>Outbox</td><td>{m.outbox.pending} pending · {m.outbox.sent} sent · {m.outbox.dead} dead</td></tr>
          <tr><td>Alert</td><td className={page ? "bad" : "ok"}>{page ? `PAGE: ${s.incidents.incident.title}` : "quiet"}</td></tr>
        </tbody>
      </table>
    </div>
  );
}

function Step({ id, title, text, children, out }: { id: string; title: string; text: string; children: ReactNode; out: unknown }) {
  return (
    <div className="card" id={id}>
      <h2>{title}</h2>
      <p className="muted">{text}</p>
      {children}
      <Json v={out} />
    </div>
  );
}

function App() {
  const [s, setS] = useState<State | null>(null);
  const [out, setOut] = useState<Record<string, unknown>>({});
  const refresh = useCallback(async () => setS(await load()), []);
  useEffect(() => { void refresh(); }, [refresh]);

  const act = (key: string, fn: () => Promise<unknown>) => async () => {
    const r = await fn();
    setOut((o) => ({ ...o, [key]: r }));
    await refresh();
  };
  const post = async (path: string, body?: unknown) => { const r = await call("POST", path, body ?? {}); return { status: r.status, ...r.body }; };
  const idem = async () => {
    const k = `ui-${crypto.randomUUID()}`;
    const a = await call("POST", "/api/payouts", { accountId: 1, amountCents: 20000 }, { "idempotency-key": k });
    const b = await call("POST", "/api/payouts", { accountId: 1, amountCents: 20000 }, { "idempotency-key": k });
    return { first: a.body, second: b.body, secondWasReplay: b.headers.get("idempotent-replay"), requestId: b.headers.get("x-request-id") };
  };

  if (!s) return <main><p>Loading…</p></main>;
  return (
    <main>
      <h1>Trader payout release and incident desk</h1>
      <p className="muted">
        A payout service for funded traders: onboarding gate, one ledger pair per payout, delivery to a payment gateway, and the operating side of it: a canary release that rolls itself back, an alert that opens an incident, a runbook, and a postmortem. Made-up data, in memory, PostgreSQL semantics.
      </p>
      <Status s={s} />

      <Step id="s1" title="1. Ship a bad build, safely" text="Build v2 has a defect: the gateway rejects its payloads. Start it as a canary on 30% of payouts, send ten payouts, then let the release gate decide." out={out.s1}>
        <button id="canary-bad" onClick={act("s1", () => post("/api/release/canary", { defect: true, percent: 30 }))}>Start canary v2 (defective)</button>
        <button id="traffic" onClick={act("s1", () => post("/api/traffic", { accountId: 1, count: 10 }))}>Send 10 payouts</button>
        <button id="gate" className="go" onClick={act("s1", () => post("/api/release/evaluate"))}>Run the release gate</button>
      </Step>

      <Step id="s2" title="2. Incident: page, runbook, recovery" text="The failure rate paged. The runbook below fills in as you work. Rollback moved unpaid payouts back to v1; wait for the retry, then resolve." out={out.s2}>
        <ol className="runbook" id="runbook">
          {s.incidents.steps.map((x: any) => (
            <li key={x.step} className={x.done ? "ok" : "muted"}>{x.done ? "✔" : "○"} {x.step}<br /><small>{x.detail}</small></li>
          ))}
        </ol>
        <button id="wait" onClick={act("s2", async () => { await post("/api/tick", { seconds: 60 }); return post("/api/dispatch"); })}>Wait 60 seconds, dispatch</button>
        <button id="replay" onClick={act("s2", async () => { const r = await post("/api/replay-dead"); return { replay: r, dispatch: await post("/api/dispatch") }; })}>Replay dead letters</button>
        <button id="resolve" className="go" onClick={act("s2", () => post("/api/incidents/resolve"))}>Resolve and write the postmortem</button>
      </Step>

      <Step id="s3" title="3. Ship a good build" text="Same path with a healthy build (v3, after the rollback of v2): the gate sees every canary delivery succeed and promotes it to all payouts." out={out.s3}>
        <button id="canary-good" onClick={act("s3", () => post("/api/release/canary", { defect: false, percent: 30 }))}>Start canary v3 (healthy)</button>
        <button id="traffic-good" onClick={act("s3", () => post("/api/traffic", { accountId: 1, count: 10 }))}>Send 10 payouts</button>
        <button id="gate-good" className="go" onClick={act("s3", () => post("/api/release/evaluate"))}>Run the release gate</button>
      </Step>

      <Step id="s4" title="4. Payout correctness underneath" text="Casey is still onboarding; Avery asks for $200 twice with one Idempotency-Key and gets one payout." out={out.s4}>
        <button id="casey" onClick={act("s4", async () => post("/api/payouts", { accountId: 3, amountCents: 1000 }))}>Casey requests a payout</button>
        <button id="idem" className="go" onClick={act("s4", idem)}>Send $200 twice with one key</button>
        <table><tbody>{s.accounts.map((a) => <tr key={a.id}><td>{a.name}</td><td>{a.status}</td><td>{money(a.balanceCents)}</td></tr>)}</tbody></table>
      </Step>

      <div className="card" id="obs">
        <h2>5. What you can see</h2>
        <p className="muted">Ledger invariants, structured request logs with request ids, and a Prometheus-style <a href="/metrics">/metrics</a> page.</p>
        <ul>{s.checks.map((c) => <li key={c.name} className={c.ok ? "ok" : "bad"}>{c.ok ? "PASS" : "FAIL"} {c.name} <small>({c.detail})</small></li>)}</ul>
        <Json v={s.logs.slice(0, 6)} />
        <Json v={s.release.history} />
        <button id="refresh" onClick={refresh}>Refresh</button>
      </div>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
