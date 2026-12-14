import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Job = {
  id: number; track: string; op: string; status: string; attempts: number;
  steps: { name: string; done: boolean; ms: number | null }[];
  ledger: { kind: string; ref: string; units: number; microUsd: number }[];
  totalMicroUsd: number;
};
type Cost = {
  byKind: { kind: string; units: number; microUsd: number }[];
  delivery: { gets: number; bytes: number; microUsd: number };
  completedJobs: number; totalMicroUsd: number; perCompletedJobMicroUsd: number | null;
};

const usd = (m: number) => `$${(m / 1e6).toFixed(5)}`;
const STEMS = ["drums", "bass", "chords", "hats"];

const SCENARIOS = [
  { label: "Separate Night Drive into 4 stems", trackId: "night-drive", op: "separate", flaky: false },
  { label: "Preview Basement Loop (1 stem)", trackId: "basement-loop", op: "preview", flaky: false },
  { label: "Separate Glass Hats, GPU worker dies mid-run", trackId: "glass-hats", op: "separate", flaky: true },
];

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  return (await fetch(path, init)).json();
}

function App() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [cost, setCost] = useState<Cost | null>(null);
  const [lastKey, setLastKey] = useState<{ key: string; body: object } | null>(null);
  const [msg, setMsg] = useState("");
  const [probe, setProbe] = useState<string[]>([]);

  const refresh = useCallback(async () => {
    setJobs(await api<Job[]>("/api/jobs"));
    setCost(await api<Cost>("/api/cost"));
  }, []);

  useEffect(() => {
    void refresh();
    const t = setInterval(() => void refresh(), 700);
    return () => clearInterval(t);
  }, [refresh]);

  const send = async (key: string, body: object) => {
    const res = await fetch("/api/jobs", { method: "POST", headers: { "content-type": "application/json", "idempotency-key": key }, body: JSON.stringify(body) });
    const out = await res.json();
    setMsg(out.replayed ? `HTTP ${res.status}: same Idempotency-Key, job #${out.id} returned, nothing re-run, nothing re-billed.` : `HTTP ${res.status}: job #${out.id} accepted.`);
    void refresh();
  };
  const run = (s: (typeof SCENARIOS)[number]) => {
    const key = crypto.randomUUID();
    const body = { trackId: s.trackId, op: s.op, flaky: s.flaky };
    setLastKey({ key, body });
    void send(key, body);
  };

  const probeDelivery = async (track: string) => {
    const url = `/audio/${track}/drums.wav`;
    const lines: string[] = [];
    const full = await fetch(url);
    const tag = full.headers.get("etag") ?? "";
    lines.push(`GET full -> ${full.status}, ${(await full.arrayBuffer()).byteLength} bytes, ETag ${tag}`);
    const part = await fetch(url, { headers: { range: "bytes=0-1023" } });
    lines.push(`GET Range 0-1023 -> ${part.status}, Content-Range ${part.headers.get("content-range")}`);
    const cached = await fetch(url, { headers: { "if-none-match": tag } });
    lines.push(`GET If-None-Match -> ${cached.status} (no body), Cache-Control ${cached.headers.get("cache-control")}`);
    setProbe(lines);
    void refresh();
  };

  return (
    <main>
      <h1>Stem job and cost desk</h1>
      <p className="lead">
        A producer asks for an AI stem split. The job runs as durable steps on a queue, survives a lost GPU worker without double billing,
        is safe to resubmit, and every request ends with an exact cost line. Audio is served with Range and ETag support.
      </p>

      <h2>1. Submit a job (about 3 minutes for all steps)</h2>
      <div className="card">
        {SCENARIOS.map((s) => <button key={s.label} onClick={() => run(s)}>{s.label}</button>)}
        <div>
          <button className="alt" disabled={!lastKey} onClick={() => lastKey && void send(lastKey.key, lastKey.body)}>
            Send the last request again (same Idempotency-Key)
          </button>
        </div>
        <div>{msg}</div>
      </div>

      <h2>2. Jobs</h2>
      {jobs.length === 0 && <div className="card">No jobs yet.</div>}
      {jobs.map((j) => (
        <div className="card" key={j.id}>
          <b>#{j.id} {j.op} {j.track}</b> <span className={`status-${j.status}`}>{j.status}</span> (attempt {j.attempts}) cost <b>{usd(j.totalMicroUsd)}</b>
          <div className="steps">{j.steps.map((s) => <span key={s.name} className={s.done ? "done" : ""}>{s.name}{s.ms !== null ? ` ${s.ms}ms` : ""}</span>)}</div>
          <table>
            <thead><tr><th>cost line</th><th>ref</th><th>units</th><th>micro-USD</th></tr></thead>
            <tbody>{j.ledger.map((l, i) => <tr key={i}><td>{l.kind}</td><td>{l.ref}</td><td>{l.units}</td><td>{l.microUsd}</td></tr>)}</tbody>
          </table>
          {j.status === "done" && (j.op === "separate" ? STEMS : ["drums"]).map((st) => (
            <div key={st}>{st}<audio controls preload="none" src={`/audio/${j.track}/${st}.wav`} /></div>
          ))}
          {j.status === "done" && <button className="alt" onClick={() => void probeDelivery(j.track)}>Probe delivery headers for {j.track}</button>}
        </div>
      ))}
      {probe.length > 0 && <div className="card">{probe.map((l) => <div key={l}><code>{l}</code></div>)}</div>}

      <h2>3. Cost per request</h2>
      <div className="card">
        {cost && (
          <>
            <table>
              <thead><tr><th>kind</th><th>units</th><th>micro-USD</th></tr></thead>
              <tbody>
                {cost.byKind.map((r) => <tr key={r.kind}><td>{r.kind}</td><td>{r.units}</td><td>{r.microUsd}</td></tr>)}
                <tr><td>delivery ({cost.delivery.gets} GETs, {cost.delivery.bytes} bytes)</td><td>{cost.delivery.gets}</td><td>{cost.delivery.microUsd}</td></tr>
              </tbody>
            </table>
            <p>Total {usd(cost.totalMicroUsd)} over {cost.completedJobs} completed job(s){cost.perCompletedJobMicroUsd !== null && <>, <b>{usd(cost.perCompletedJobMicroUsd)} per completed job</b></>}.</p>
          </>
        )}
      </div>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
