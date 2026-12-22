import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Fixes } from "../src/api.ts";
import type { InstitutionStats, Report, Signature } from "../src/analyze.ts";

const NONE: Fixes = { idempotency: false, breaker: false, cache: false };

const ACTIONS: { key: keyof Fixes; title: string; why: (r: Report) => string }[] = [
  {
    key: "idempotency",
    title: "Send our idempotency key to the bank on every retry",
    why: (r) => `${r.doubleDebits} payments were debited more than once (${money(r.doubleDebitedCents)} taken twice).`,
  },
  {
    key: "breaker",
    title: "Add a circuit breaker per institution and hold payments while it is open",
    why: (r) => `Banks that were working fine were caught too: their p95 reached ${ms(r.healthyP95Ms)} waiting for a connection the failing bank was holding.`,
  },
  {
    key: "cache",
    title: "Cache balance reads for 60 seconds",
    why: () => "Repeat reads of the same account go to the bank every time and use up connections.",
  },
];

const ms = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(1)} s` : `${n} ms`);
const pct = (n: number) => `${(n * 100).toFixed(1)}%`;
const money = (cents: number) => `$${(cents / 100).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

async function run(fixes: Fixes): Promise<Report> {
  const res = await fetch("/api/replay", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(fixes) });
  if (!res.ok) throw new Error(`Replay failed with status ${res.status}`);
  return res.json();
}

function Tile(props: { label: string; value: string; before?: string; bad: boolean }) {
  return (
    <div className="tile">
      <span className="mute">{props.label}</span>
      <b className={props.bad ? "bad" : "good"}>{props.value}</b>
      <span className="mute">{props.before ? `was ${props.before} with no fixes` : "\u00a0"}</span>
    </div>
  );
}

function Chart({ timeline }: { timeline: Report["timeline"] }) {
  const max = Math.max(1000, ...timeline.flatMap((t) => [t.failingP95Ms, t.othersP95Ms]));
  const line = (pick: (t: Report["timeline"][number]) => number) =>
    timeline.map((t, i) => `${(i / (timeline.length - 1)) * 1000},${140 - (pick(t) / max) * 130}`).join(" ");
  return (
    <>
      <svg viewBox="0 0 1000 150" preserveAspectRatio="none" role="img" aria-label="p95 latency over the replay">
        <line x1="0" x2="1000" y1="140" y2="140" stroke="#e2e7ef" />
        <polyline fill="none" stroke="#c0362c" strokeWidth="2.5" points={line((t) => t.failingP95Ms)} />
        <polyline fill="none" stroke="#2456c6" strokeWidth="2.5" points={line((t) => t.othersP95Ms)} />
      </svg>
      <p className="mute">
        <span className="bad">Red: Harbor Student Loans.</span> Blue: the other four banks. Peak {ms(max)}. Harbor starts timing out 60 seconds in.
      </p>
    </>
  );
}

function Trace({ signature }: { signature: Signature }) {
  const e = signature.sample;
  const total = Math.max(e.latencyMs, ...e.spans.map((s) => s.startMs + s.durationMs));
  return (
    <section id="trace">
      <h2>
        Request trace: {e.id} · {e.method} {e.path} → {e.status} in {ms(e.latencyMs)}
      </h2>
      {e.spans.length === 0 && <p>{e.message}. No call reached the bank.</p>}
      {e.spans.map((s, i) => (
        <div className="span" key={i}>
          <span>{s.label}</span>
          <div className="track">
            <div className={`bar ${s.status}`} style={{ left: `${(s.startMs / total) * 100}%`, width: `${(s.durationMs / total) * 100}%` }} />
          </div>
          <span className="mute">{ms(s.durationMs)}</span>
        </div>
      ))}
    </section>
  );
}

function notes(before: Report, after: Report | null, fixes: Fixes): string {
  const lines = [
    "Incident: Harbor Student Loans timeouts",
    `Impact: ${before.doubleDebits} payments debited more than once (${money(before.doubleDebitedCents)}), error rate ${pct(before.errorRate)}, p95 ${ms(before.p95Ms)}.`,
    "",
    "Action items:",
    ...ACTIONS.map((a) => `- [${fixes[a.key] ? "x" : " "}] ${a.title}. Evidence: ${a.why(before)}`),
  ];
  if (after) lines.push("", `Replay with ticked items: ${after.doubleDebits} double debits, error rate ${pct(after.errorRate)}, p95 ${ms(after.p95Ms)}, ${after.queued} payments held.`);
  return lines.join("\n");
}

function App() {
  const [before, setBefore] = useState<Report | null>(null);
  const [after, setAfter] = useState<Report | null>(null);
  const [fixes, setFixes] = useState<Fixes>(NONE);
  const [bank, setBank] = useState("harbor");
  const [code, setCode] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [showNotes, setShowNotes] = useState(false);

  useEffect(() => {
    run(NONE).then(setBefore, (e) => setError(String(e))).finally(() => setBusy(false));
  }, []);

  const replayWithFixes = () => {
    setBusy(true);
    setCode(null);
    run(fixes).then(setAfter, (e) => setError(String(e))).finally(() => setBusy(false));
  };

  if (error) return <main><p className="bad">{error}</p></main>;
  if (!before) return <main><p>Replaying 30,000 API requests…</p></main>;
  const shown = after ?? before;
  const was = <T,>(f: (r: Report) => T) => (after ? f(before) : undefined);
  const signatures = shown.signatures.filter((s) => s.institution === bank).slice(0, 7);
  const selected = signatures.find((s) => `${s.method} ${s.code}` === code);

  return (
    <main>
      <h1>Payment API incident desk</h1>
      <p>
        Borrowers at Harbor Student Loans say they were charged twice, and requests for every other bank are slow or failing. Find the cause in the request logs, choose the
        fixes, and replay the same traffic to prove they work.
      </p>
      <p className="mute">
        Invented data. {shown.requests.toLocaleString("en-US")} requests run through the API's own request handler against simulated banks, in {Math.round(shown.wallMs)} ms of
        server time ({Math.round(shown.requests / (shown.wallMs / 1000)).toLocaleString("en-US")} requests per second, one process, no network).
      </p>

      <div className="tiles">
        <Tile label="Payments debited twice" value={String(shown.doubleDebits)} before={was((r) => String(r.doubleDebits))} bad={shown.doubleDebits > 0} />
        <Tile label="Failed requests (5xx)" value={pct(shown.errorRate)} before={was((r) => pct(r.errorRate))} bad={shown.errorRate > 0.02} />
        <Tile label="p95 latency, the other four banks" value={ms(shown.healthyP95Ms)} before={was((r) => ms(r.healthyP95Ms))} bad={shown.healthyP95Ms > 1000} />
        <Tile label="Payments held for later" value={String(shown.queued)} before={was((r) => String(r.queued))} bad={false} />
      </div>

      <section>
        <h2>p95 latency over time {after ? "(with fixes)" : "(no fixes)"}</h2>
        <Chart timeline={shown.timeline} />
        {after && fixes.breaker && <p className="mute">With the breaker on, each red spike is it letting a few calls through to see whether Harbor has recovered.</p>}
      </section>

      <div className="cols">
        <section>
          <h2>Banks</h2>
          <table>
            <thead><tr><th>Bank</th><th>Requests</th><th>Failed</th><th>p95</th><th>Twice</th></tr></thead>
            <tbody>
              {shown.institutions.map((i: InstitutionStats) => (
                <tr key={i.id} className={`pick ${bank === i.id ? "on" : ""}`} onClick={() => { setBank(i.id); setCode(null); }}>
                  <td>{i.name}</td><td>{i.requests}</td><td>{pct(i.errorRate)}</td><td>{ms(i.p95Ms)}</td><td>{i.doubleDebits}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section>
          <h2>Log patterns for {shown.institutions.find((i) => i.id === bank)!.name}</h2>
          <table>
            <thead><tr><th>Code</th><th>Call</th><th>Count</th></tr></thead>
            <tbody>
              {signatures.map((s) => (
                <tr key={`${s.method} ${s.code}`} className={`pick ${selected === s ? "on" : ""}`} onClick={() => setCode(`${s.method} ${s.code}`)}>
                  <td><code>{s.code}</code><div className="mute">{s.message}</div></td><td>{s.method}</td><td>{s.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {signatures.length === 0 && <p className="mute">Nothing unusual in this bank's logs.</p>}
        </section>
      </div>

      {selected && <Trace signature={selected} />}

      <section>
        <h2>Action items</h2>
        {ACTIONS.map((a) => (
          <label className="fix" key={a.key}>
            <input type="checkbox" checked={fixes[a.key]} onChange={(e) => setFixes({ ...fixes, [a.key]: e.target.checked })} />
            <span><b>{a.title}</b><br /><span className="mute">{a.why(before)}</span></span>
          </label>
        ))}
        <p style={{ marginTop: 10 }}>
          <button onClick={replayWithFixes} disabled={busy}>{busy ? "Replaying…" : "Replay with these fixes"}</button>{" "}
          <button className="plain" onClick={() => setShowNotes(!showNotes)}>{showNotes ? "Hide incident notes" : "Write incident notes"}</button>
        </p>
        {showNotes && <pre>{notes(before, after, fixes)}</pre>}
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
