import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

const visitor = (() => {
  let v = sessionStorage.getItem("visitor");
  if (!v) {
    v = Math.random().toString(36).slice(2, 12);
    sessionStorage.setItem("visitor", v);
  }
  return v;
})();

async function api<T>(path: string, init?: RequestInit & { headers?: Record<string, string> }): Promise<T> {
  const r = await fetch(path, { ...init, headers: { "x-visitor-id": visitor, "content-type": "application/json", ...init?.headers } });
  return (await r.json()) as T;
}

type Tab = "ship" | "own" | "delete";

function Ship() {
  const [release, setRelease] = useState<"v141" | "v142">("v142");
  const [flaky, setFlaky] = useState(true);
  const [rows, setRows] = useState<{ id: number; key: string; student: string; answer: string }[]>([]);
  const [dups, setDups] = useState(0);
  const [log, setLog] = useState<string[]>([]);
  const [n, setN] = useState(1);

  const refresh = async () => {
    const d = await api<{ rows: typeof rows; duplicates: number }>("/api/submissions");
    setRows(d.rows);
    setDups(d.duplicates);
  };
  useEffect(() => {
    void refresh();
  }, []);

  const submit = async () => {
    const key = `${visitor}-${Date.now()}-${n}`;
    setN(n + 1);
    const send = () =>
      api<{ id: number; deduped: boolean }>("/api/submissions", {
        method: "POST",
        headers: { "idempotency-key": key },
        body: JSON.stringify({ student: "Student " + n, answer: "Answer " + n, release }),
      });
    const lines = [`POST with Idempotency-Key ${key.slice(-8)}`];
    const first = await send();
    if (flaky) {
      lines.push("classroom wifi dropped the response; the browser saw a timeout, so the queue retries");
      const second = await send();
      lines.push(second.deduped ? "retry answered from the stored first write (deduped)" : "retry stored a SECOND copy");
    } else lines.push(`stored as #${first.id}`);
    setLog((l) => [...lines, ...l].slice(0, 12));
    await refresh();
  };

  return (
    <section>
      <h2>1. Ship a feature that survives bad classroom wifi</h2>
      <ol className="steps">
        <li>Leave "flaky wifi" on and release v142, press Submit twice: the same answer is stored twice.</li>
        <li>Switch to release v141 and submit again: the retry is deduped by its key.</li>
      </ol>
      <label>
        Release
        <select value={release} onChange={(e) => setRelease(e.target.value as "v141" | "v142")}>
          <option value="v142">v142 (no server idempotency check)</option>
          <option value="v141">v141 (key check on server)</option>
        </select>
      </label>
      <label>
        <input type="checkbox" checked={flaky} onChange={(e) => setFlaky(e.target.checked)} /> flaky wifi (response lost, client retries)
      </label>
      <button className="act" onClick={submit}>Submit answer</button>
      <p>
        Stored rows: <b>{rows.length}</b> · duplicate writes: <b className={dups ? "bad" : "ok"}>{dups}</b>
      </p>
      {log.length > 0 && <pre>{log.join("\n")}</pre>}
      <table>
        <tbody>
          {rows.slice(-8).map((r) => (
            <tr key={r.id}>
              <td>#{r.id}</td>
              <td>{r.student}</td>
              <td>{r.answer}</td>
              <td>
                <span className="tag">{r.key.slice(-8)}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

interface Incident {
  minutes: { t: number; rate: number; burn5: number }[];
  deploys: { t: number; release: string; summary: string }[];
  page: { firedAt: number; shortBurn: number; longBurn: number } | null;
}
interface Diag {
  onsetMinute: number | null;
  culprit: { release: string; summary: string } | null;
  segment: { district: string; shareOfErrors: number } | null;
  duplicateKeys: number;
  hypothesis: string;
  evidence: string[];
}
interface LogRow {
  t: number;
  district: string;
  status: number;
  ms: number;
  release: string;
  attempt: number;
  note?: string;
}

function Own() {
  const [inc, setInc] = useState<Incident | null>(null);
  const [diag, setDiag] = useState<Diag | null>(null);
  const [logs, setLogs] = useState<LogRow[]>([]);
  const [pm, setPm] = useState<{ text: string; source: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void api<Incident>("/api/incident").then(setInc);
  }, []);
  if (!inc) return <section>Loading telemetry…</section>;

  const max = Math.max(0.2, ...inc.minutes.map((m) => m.rate));
  const pts = inc.minutes.map((m) => `${(m.t / 59) * 600},${100 - (m.rate / max) * 95}`).join(" ");
  const investigate = async () => {
    setDiag(await api<Diag>("/api/diagnosis"));
    setLogs(await api<LogRow[]>("/api/logs?from=" + (inc.page ? inc.page.firedAt - 3 : 38)));
  };
  const draft = async () => {
    setBusy(true);
    try {
      setPm(await api<{ text: string; source: string }>("/api/postmortem", { method: "POST", body: "{}" }));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section>
      <h2>2. Own it in production: page, find the cause, write it up</h2>
      <ol className="steps">
        <li>Read the 5xx rate for the last hour of the submission endpoint.</li>
        <li>Press Investigate: logs are grouped by release, district and idempotency key.</li>
        <li>Press Draft postmortem.</li>
      </ol>
      <svg viewBox="0 0 600 110" width="100%" role="img" aria-label="5xx rate per minute">
        <polyline fill="none" stroke="#b42318" strokeWidth="2" points={pts} />
        {inc.deploys.slice(1).map((d) => (
          <g key={d.release}>
            <line x1={(d.t / 59) * 600} x2={(d.t / 59) * 600} y1="0" y2="100" stroke="#1d4ed8" strokeDasharray="4" />
            <text x={(d.t / 59) * 600 + 4} y="12" fontSize="11" fill="#1d4ed8">deploy {d.release}</text>
          </g>
        ))}
        {inc.page && (
          <g>
            <circle cx={(inc.page.firedAt / 59) * 600} cy="50" r="5" fill="#b42318" />
            <text x={(inc.page.firedAt / 59) * 600 + 8} y="60" fontSize="11" fill="#b42318">page at minute {inc.page.firedAt}</text>
          </g>
        )}
      </svg>
      {inc.page && (
        <p>
          SLO 99.5%: <b className="bad">page fired at minute {inc.page.firedAt}</b>, burn rate {inc.page.shortBurn}× over 5 min and {inc.page.longBurn}× over 15 min (threshold 14.4×).
        </p>
      )}
      <button className="act" onClick={investigate}>Investigate</button>{" "}
      <button className="act" onClick={draft} disabled={busy}>{busy ? "Drafting…" : "Draft postmortem"}</button>
      {diag && (
        <>
          <h3>Findings</h3>
          <ul>{diag.evidence.map((e) => <li key={e}>{e}</li>)}</ul>
          <p><b>Hypothesis:</b> {diag.hypothesis}</p>
          <table>
            <thead><tr><th>min</th><th>district</th><th>status</th><th>ms</th><th>release</th><th>attempt</th><th>note</th></tr></thead>
            <tbody>
              {logs.slice(0, 10).map((l, i) => (
                <tr key={i}><td>{l.t}</td><td>{l.district}</td><td>{l.status}</td><td>{l.ms}</td><td>{l.release}</td><td>{l.attempt}</td><td>{l.note}</td></tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {pm && (
        <>
          <h3>Postmortem draft <span className="tag">{pm.source}</span></h3>
          <pre>{pm.text}</pre>
        </>
      )}
    </section>
  );
}

interface Sweep {
  files: { name: string; source: string }[];
  unused: { file: string; symbol: string; lines: number; reason: string }[];
  lines: number;
}
interface Applied {
  files: { name: string; source: string }[];
  removed: { file: string; symbol: string; lines: number }[];
  remaining: unknown[];
  linesBefore: number;
  linesAfter: number;
}

function Delete() {
  const [sw, setSw] = useState<Sweep | null>(null);
  const [done, setDone] = useState<Applied | null>(null);
  useEffect(() => {
    void api<Sweep>("/api/sweep").then(setSw);
  }, []);
  if (!sw) return <section>Scanning…</section>;
  const apply = async () => setDone(await api<Applied>("/api/sweep/apply", { method: "POST", body: "{}" }));
  const files = done ? done.files : sw.files;
  return (
    <section>
      <h2>3. Refactor and delete, with tests behind it</h2>
      <ol className="steps">
        <li>Read what the sweep found in this small codebase ({sw.lines} lines, 4 files).</li>
        <li>Press Delete unused: it removes them and sweeps again until nothing is left.</li>
      </ol>
      <table>
        <thead><tr><th>file</th><th>symbol</th><th>lines</th><th>why</th></tr></thead>
        <tbody>
          {(done ? done.removed : sw.unused).map((u) => (
            <tr key={u.file + u.symbol}><td>{u.file}</td><td>{u.symbol}</td><td>{u.lines}</td><td>{"reason" in u ? (u as { reason: string }).reason : "deleted"}</td></tr>
          ))}
        </tbody>
      </table>
      <p>
        <button className="act" onClick={apply} disabled={!!done}>Delete unused</button>
        {done && <> <b className="ok">{done.linesBefore} → {done.linesAfter} lines, {done.remaining.length} unused left.</b></>}
      </p>
      {files.map((f) => (
        <details key={f.name}>
          <summary>{f.name}</summary>
          <pre>{f.source}</pre>
        </details>
      ))}
    </section>
  );
}

function App() {
  const [tab, setTab] = useState<Tab>("ship");
  const tabs: [Tab, string][] = [["ship", "1 Ship"], ["own", "2 Own"], ["delete", "3 Delete"]];
  return (
    <main>
      <h1>Classroom lesson-submission service</h1>
      <p className="lead">React and TypeScript on the front, Node.js behind it. Telemetry is a seeded simulation of one bad release; the code paths are real.</p>
      <nav role="tablist">
        {tabs.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{label}</button>
        ))}
      </nav>
      {tab === "ship" && <Ship />}
      {tab === "own" && <Own />}
      {tab === "delete" && <Delete />}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
