import { memo, useCallback, useEffect, useRef, useState } from "react";
import { money, perMediaHour, seconds, stateLabel } from "./format";

type Job = { id: number; customer: string; file: string; minutes: number; state: string; attempts: number; worker: number; error: string; seconds: number };
type Run = { policy: string; files: number; clearSeconds: number; p95Seconds: number; peakWorkers: number; cost: number; done: boolean; mediaMinutes: number; idlePerHour: number };
type State = {
  jobs: Job[]; policies: { key: string; label: string }[]; policy: string; workers: number; busy: number; waiting: number;
  done: number; dead: number; p95Seconds: number; duplicates: number; crashes: number; runs: Run[]; samples: { waiting: number; workers: number }[];
};
type Detail = { job: Job; events: { at: string; message: string }[]; segments: { seq: number; start: number; text: string }[] };
type Write = { method: string; passages: number; statements: number; millis: number };

async function call<T>(path: string, post = false): Promise<T> {
  const r = await fetch(path, post ? { method: "POST" } : undefined);
  const body = await r.json();
  if (!r.ok) throw new Error(body.error ?? r.statusText);
  return body as T;
}

const Row = memo(function Row({ j, open }: { j: Job; open: (id: number) => void }) {
  return (
    <tr>
      <td><button className="link" onClick={() => open(j.id)}>{j.file}</button></td>
      <td>{j.customer}</td>
      <td>{j.minutes}</td>
      <td><span className={`tag ${j.state}`}>{stateLabel[j.state]}</span></td>
      <td>{j.attempts}</td>
      <td>{seconds(j.seconds)}</td>
    </tr>
  );
}, (a, b) => a.j.state === b.j.state && a.j.attempts === b.j.attempts && a.j.seconds === b.j.seconds && a.j.id === b.j.id && a.j.file === b.j.file);

function Chart({ samples }: { samples: State["samples"] }) {
  const top = Math.max(8, ...samples.map((s) => s.waiting));
  const line = (pick: (s: State["samples"][number]) => number) =>
    samples.map((s, i) => `${(i / Math.max(samples.length - 1, 1)) * 600},${100 - (pick(s) / top) * 96}`).join(" ");
  return (
    <figure>
      <svg viewBox="0 0 600 102" preserveAspectRatio="none" role="img" aria-label="Files waiting and workers over time">
        <polyline className="waiting" points={line((s) => s.waiting)} />
        <polyline className="workers" points={line((s) => s.workers)} />
      </svg>
      <figcaption><span className="key waiting" />Files waiting <span className="key workers" />Workers running</figcaption>
    </figure>
  );
}

const reveal = (el: HTMLElement | null) => el?.scrollIntoView({ block: "nearest" });

export default function App() {
  const [s, setState] = useState<State>();
  const [detail, setDetail] = useState<Detail>();
  const [writes, setWrites] = useState<Write[]>();
  const [message, setMessage] = useState("");
  const [filter, setFilter] = useState("all");
  const openID = useRef(0);

  const refresh = useCallback(async () => {
    setState(await call<State>("/api/state"));
    const id = openID.current;
    if (id) {
      const d = await call<Detail>(`/api/jobs/${id}`).catch(() => undefined);
      if (openID.current === id) setDetail(d);
    }
  }, []);

  useEffect(() => {
    let live = true;
    let timer = 0;
    const loop = async () => {
      await refresh().catch(() => setMessage("The service is not answering."));
      if (live) timer = window.setTimeout(loop, 500);
    };
    loop();
    return () => { live = false; clearTimeout(timer); };
  }, [refresh]);

  const act = async (path: string, note: (r: any) => string = () => "") => {
    try {
      setMessage(note(await call(path, true)));
      await refresh();
    } catch (e) {
      setMessage((e as Error).message);
    }
  };
  const open = useCallback((id: number) => {
    openID.current = id;
    setDetail(undefined);
    refresh();
  }, [refresh]);
  const close = () => { openID.current = 0; setDetail(undefined); };

  if (!s) return <main><p>Loading...</p></main>;
  const running = s.runs.some((r) => !r.done);
  const parked = s.jobs.filter((j) => j.state === "dead");
  const shown = s.jobs.filter((j) => filter === "all" || j.state === filter);

  return (
    <main>
      <h1>Audio and video files in, transcripts out</h1>
      <p>A Go job service that scales its workers to the backlog, survives a worker crash without saving anything twice, and shows what each batch cost.</p>

      <section className="controls">
        <label>Worker policy
          <select value={s.policy} onChange={(e) => act(`/api/policy/${e.target.value}`)}>
            {s.policies.map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}
          </select>
        </label>
        <button className="primary" disabled={running} onClick={() => { setFilter("all"); close(); act("/api/batch", () => "40 files sent. One was sent twice on purpose."); }}>Send 40 files</button>
        <button onClick={() => act("/api/crash", (j: Job) => `Worker ${j.worker} killed while holding ${j.file}.`)}>Crash a busy worker</button>
        <button onClick={() => { close(); setWrites(undefined); act("/api/reset"); }}>Reset</button>
      </section>
      <p className="message" role="status">{message}</p>

      <section className="stats">
        <div><b>{s.waiting}</b>Files waiting</div>
        <div><b>{s.busy} / {s.workers}</b>Busy / running workers</div>
        <div><b>{s.done}</b>Transcripts done</div>
        <div><b>{seconds(s.p95Seconds)}</b>95th percentile turnaround</div>
        <div><b>{s.duplicates}</b>Repeat uploads ignored</div>
        <div><b>{s.dead}</b>Need a person</div>
      </section>
      <Chart samples={s.samples} />

      {parked.length > 0 && (
        <section className="alert">
          <h2>Needs a person</h2>
          {parked.map((j) => (
            <p key={j.id}>
              <button className="link" onClick={() => open(j.id)}>{j.file}</button>: {j.error}, after {j.attempts} attempts.{" "}
              <button onClick={() => act(`/api/jobs/${j.id}/requeue`, () => `${j.file} requeued with a repaired file.`)}>Replace file and requeue</button>
            </p>
          ))}
        </section>
      )}

      {detail && (
        <section className="detail" ref={reveal}>
          <h2>{detail.job.file} <button onClick={close}>Close</button></h2>
          <p>{detail.job.customer}, {detail.job.minutes} minutes, {stateLabel[detail.job.state]}</p>
          <h3>History</h3>
          <ol>{detail.events.map((e, i) => <li key={i}><time>{new Date(e.at).toLocaleTimeString()}</time> {e.message}</li>)}</ol>
          <h3>Transcript</h3>
          {detail.segments.length === 0 ? <p>Not transcribed yet.</p> : (
            <ul className="transcript">{detail.segments.map((g) => <li key={g.seq}><time>{g.start / 60}:00</time> {g.text}</li>)}</ul>
          )}
        </section>
      )}

      <h2>Cost and speed by batch</h2>
      <p>Send the same 40 files under each worker policy and compare. One second here stands for one minute of fleet time at $0.90 per worker hour.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Policy</th><th>Cleared in</th><th>95th percentile</th><th>Peak workers</th><th>Worker cost</th><th>Cost per media hour</th><th>Idle fleet per hour</th></tr></thead>
          <tbody>
            {s.runs.map((r, i) => (
              <tr key={i}>
                <td>{r.policy}{r.done ? "" : " (running)"}</td><td>{seconds(r.clearSeconds)}</td><td>{seconds(r.p95Seconds)}</td>
                <td>{r.peakWorkers}</td><td>{money(r.cost)}</td>
                <td>{r.done ? perMediaHour(r.cost, r.mediaMinutes) : "-"}</td>
                <td>{money(r.idlePerHour)}</td>
              </tr>
            ))}
            {s.runs.length === 0 && <tr><td colSpan={7}>No batch sent yet.</td></tr>}
          </tbody>
        </table>
      </div>

      <h2>Write path</h2>
      <p>A long recording produces hundreds of passages. Time both ways of saving 600 of them in this database.</p>
      <button onClick={async () => { try { setWrites(await call<Write[]>("/api/measure-writes", true)); } catch (e) { setMessage((e as Error).message); } }}>Measure write path</button>
      {writes && (
        <div className="scroll">
          <table>
            <thead><tr><th>Method</th><th>Statements</th><th>Time</th></tr></thead>
            <tbody>{writes.map((w) => <tr key={w.method}><td>{w.method}</td><td>{w.statements}</td><td>{w.millis.toFixed(1)} ms</td></tr>)}</tbody>
          </table>
        </div>
      )}

      <h2>Files</h2>
      <label>Show
        <select value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="all">All files</option>
          {Object.entries(stateLabel).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </label>
      <div className="scroll files">
        <table>
          <thead><tr><th>File</th><th>Customer</th><th>Minutes</th><th>State</th><th>Attempts</th><th>Turnaround</th></tr></thead>
          <tbody>
            {shown.map((j) => <Row key={j.id} j={j} open={open} />)}
            {shown.length === 0 && <tr><td colSpan={6}>No files. Press Send 40 files.</td></tr>}
          </tbody>
        </table>
      </div>
    </main>
  );
}
