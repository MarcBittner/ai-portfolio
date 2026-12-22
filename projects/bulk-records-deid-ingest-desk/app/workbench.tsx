"use client";

import { useCallback, useEffect, useState } from "react";

type Attempt = { startedAtChunk: number; endedAtChunk: number; ms: number; peakHeapMb: number; error?: string };
type Run = {
  id: number; status: string; totalRows: number; chunks: number; committedChunks: number; stored: number; quarantined: number;
  quarantineSample: { record_id: string | null; reason: string }[]; duplicates: number; hits: Record<string, number>;
  leaks: Record<string, number>; leakedRows: number; disabled: string[]; attempts: Attempt[]; released: boolean;
  chunkManifest: { chunk: number; rows: number; stored: number; quarantined: number; duplicates: number; sha256: string }[];
  manifestRows: number; matchesIndependentCount: boolean | null;
};
type Snap = { run: Run | null; audit: { ok: boolean; brokenAt: number | null; entries: number } };
type Row = { record_id: string; subject: string; dob_year: number; zip3: string; category: string; amount: number; note: string };
type Model = { ddl: string; migration: string[]; timing: null | { query: string; matches: number; scanRowsExamined: number; indexRowsExamined: number; scanMs: number; indexMs: number; speedup: number } };
type Audit = { ok: boolean; brokenAt: number | null; total: number; entries: { seq: number; at: string; actor: string; action: string; detail: string; hash: string }[] };

const post = (url: string, body: unknown) => fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
const n = (x: number) => x.toLocaleString("en-US");

export default function Workbench() {
  const [tab, setTab] = useState<"ingest" | "deid" | "model" | "room">("ingest");
  const [snap, setSnap] = useState<Snap | null>(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [rows, setRows] = useState<{ rows: Row[]; total: number } | null>(null);
  const [rowsMsg, setRowsMsg] = useState("");
  const [model, setModel] = useState<Model | null>(null);
  const [audit, setAudit] = useState<Audit | null>(null);
  const [tamper, setTamper] = useState<string>("");
  const [spot, setSpot] = useState<unknown>(null);
  const [visitor] = useState(() => Math.random().toString(36).slice(2));

  const refresh = useCallback(async () => {
    setSnap(await (await fetch("/api/state")).json());
    setAudit(await (await fetch("/api/audit")).json());
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);

  const act = async (label: string, body: Record<string, unknown>) => {
    setBusy(label); setErr(""); setRows(null); setRowsMsg("");
    const r = await post("/api/run", body);
    const j = await r.json();
    if (!r.ok) setErr(j.detail); else setSnap(j);
    setAudit(await (await fetch("/api/audit")).json());
    setBusy("");
  };

  const run = snap?.run;
  const read = async (role: string, who: string, layer = "") => {
    const r = await fetch(`/api/rows?role=${role}&who=${who}&visitor=${visitor}&limit=6${layer ? "&layer=raw" : ""}`);
    const j = await r.json();
    if (r.ok) { setRows(j); setRowsMsg(`200: ${j.total} rows visible to ${who}`); } else { setRows(null); setRowsMsg(`${r.status}: ${j.detail}`); }
    setAudit(await (await fetch("/api/audit")).json());
  };

  return (
    <>
      <section className="tryit" aria-label="Guided path">
        <span className="tryit-k">Try it</span>
        <button className="pri" disabled={!!busy} onClick={() => act("start", { action: "start", rows: 60000 })}>
          {busy === "start" ? "Running..." : "1. Ingest 60,000 raw rows"}
        </button>
        <button disabled={!!busy} onClick={() => act("crash", { action: "start", rows: 60000, crashAfter: 7 })}>
          2. Same, but the worker dies at chunk 7
        </button>
        <button disabled={!!busy || run?.status !== "failed"} onClick={() => act("resume", { action: "resume" })}>3. Resume</button>
        <button disabled={!!busy} onClick={() => act("break", { action: "start", rows: 30000, disabled: ["cue_name"] })}>
          4. Break it: switch off one detector
        </button>
        <p className="tryit-look">Then open <b>De-identify</b>, <b>Data model</b> and <b>Review room</b>. Each run takes a second or two.</p>
      </section>

      {err && <div className="banner fail" style={{ margin: "10px 22px" }}>{err}</div>}

      <main className="grid" style={{ gridTemplateColumns: "minmax(0, 1fr)" }}>
        <div className="card">
          <div className="tabs" role="tablist">
            {([["ingest", "Ingest"], ["deid", "De-identify"], ["model", "Data model"], ["room", "Review room"]] as const).map(([k, l]) => (
              <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => {
                setTab(k);
                if (k === "model") void fetch("/api/model").then((r) => r.json()).then(setModel);
              }}>{l}</button>
            ))}
          </div>

          {!run && <p className="dim">No run yet. Press <b>1. Ingest 60,000 raw rows</b>.</p>}

          {tab === "ingest" && run && (
            <>
              <div className={`banner ${run.status === "complete" ? "pass" : run.status === "running" ? "pass" : "fail"}`} data-testid="status">
                Run {run.id}: {run.status === "failed" ? `FAILED, ${run.committedChunks} of ${run.chunks} chunks safely committed` : run.status === "blocked" ? "BLOCKED by the PII gate" : run.status === "complete" ? `COMPLETE, ${run.committedChunks} of ${run.chunks} chunks committed` : run.status}
              </div>
              <table>
                <tbody>
                  <tr><th>Raw rows offered</th><td>{n(run.totalRows)} in {run.chunks} chunks of 5,000</td></tr>
                  <tr><th>Stored (clean)</th><td>{n(run.stored)}</td></tr>
                  <tr><th>Quarantined</th><td>{n(run.quarantined)} {run.quarantineSample.length > 0 && <span className="dim sm">e.g. {run.quarantineSample.map((q) => `${q.record_id ?? "(no id)"}: ${q.reason}`).slice(0, 2).join("; ")}</span>}</td></tr>
                  <tr><th>Duplicates dropped</th><td>{n(run.duplicates)} <span className="dim sm">(same record_id seen twice: the primary key makes a replay safe)</span></td></tr>
                  {run.matchesIndependentCount !== null && (
                    <tr><th>Same as an uninterrupted pass</th><td>{run.matchesIndependentCount ? <span className="b ok">yes</span> : <span className="b bad">no</span>} <span className="dim sm">stored and quarantined counts equal a single clean pass over the same input</span></td></tr>
                  )}
                </tbody>
              </table>
              <h3>Attempts</h3>
              <table>
                <thead><tr><th>#</th><th>Chunks</th><th>Time</th><th>Peak heap</th><th>Outcome</th></tr></thead>
                <tbody>
                  {run.attempts.map((a, i) => (
                    <tr key={i}><td>{i + 1}</td><td>{a.startedAtChunk} to {a.endedAtChunk}</td><td>{a.ms} ms</td><td>{a.peakHeapMb} MB</td><td>{a.error ? <span className="nf">{a.error}</span> : "finished"}</td></tr>
                  ))}
                </tbody>
              </table>
              <h3>Chunk manifest (first {run.chunkManifest.length} of {run.manifestRows})</h3>
              <table className="mono sm">
                <thead><tr><th>chunk</th><th>rows</th><th>stored</th><th>quar.</th><th>sha256 of source rows</th></tr></thead>
                <tbody>{run.chunkManifest.map((c) => <tr key={c.chunk}><td>{c.chunk}</td><td>{c.rows}</td><td>{c.stored}</td><td>{c.quarantined}</td><td>{c.sha256.slice(0, 20)}...</td></tr>)}</tbody>
              </table>
              {run.status === "failed" && <p className="dim sm">Chunks commit one at a time and only after every row in them is validated and scrubbed, so the crash left nothing half-written. Press <b>3. Resume</b>: it starts at chunk {run.committedChunks}.</p>}
            </>
          )}

          {tab === "deid" && run && (
            <>
              <div className={`banner ${run.leakedRows === 0 ? "pass" : "fail"}`} data-testid="gate">
                {run.leakedRows === 0 ? "PII gate: PASS, no planted identifier survives in any stored row" : `PII gate: BLOCKED, ${n(run.leakedRows)} stored rows still carry a planted identifier. Nothing can be released.`}
              </div>
              <p className="sm dim">
                Every raw row carries ground truth about which name, phone, email, SSN and birth date were planted in it, so the gate can check the output against the truth rather than against its own detectors.
                Free-text notes are scrubbed with keyed tokens (HMAC), so the same email always maps to the same token and joins still work. Date of birth is generalized to a year, zip to three digits.
              </p>
              <table>
                <thead><tr><th>Detector</th><th>Replacements</th><th>Leaked into storage</th></tr></thead>
                <tbody>
                  {["ssn", "email", "phone", "dob", "address", "name", "cue_name"].map((d) => (
                    <tr key={d}><td className="mono">{d}{run.disabled.includes(d) && <span className="b bad">off</span>}</td><td>{n(run.hits[d] ?? 0)}</td><td>{d === "cue_name" ? n(run.leaks.nickname ?? 0) + " (nicknames)" : n(run.leaks[d] ?? 0)}</td></tr>
                  ))}
                </tbody>
              </table>
              <p className="sm dim">
                <b>cue_name</b> catches first names after phrases like &quot;Spoke with&quot;. Switch it off in step 4 and the nicknames in the notes (&quot;Jimmy&quot;, &quot;Liv&quot;) leak: the gate blocks the run and the release button stays dead.
              </p>
              <h3>Second opinion from a language model</h3>
              <button disabled={run.stored === 0 || !!busy} onClick={async () => { setBusy("spot"); setSpot(null); setSpot(await (await post("/api/spotcheck", {})).json()); setBusy(""); }}>
                {busy === "spot" ? "Asking..." : "Ask a model whether three scrubbed notes still hold personal data"}
              </button>
              {spot !== null && Array.isArray(spot) && (
                <table>
                  <tbody>{(spot as { note: string; answer: string; tier: string; label: string }[]).map((s, i) => (
                    <tr key={i}><td className="mono sm">{s.note}</td><td>{s.answer}{s.tier !== "free" && s.tier !== "cache" && <span className="b warn">{s.label || `answered by the ${s.tier} tier`}</span>}</td></tr>
                  ))}</tbody>
                </table>
              )}
              {spot !== null && !Array.isArray(spot) && <p className="sm nf">{(spot as { unavailable?: string; detail?: string }).unavailable ?? (spot as { detail?: string }).detail}</p>}
              <p className="sm dim">The model is a spot check, not the control: the code gate above decides.</p>
            </>
          )}

          {tab === "model" && (
            <>
              <p className="sm dim">The schema the stored rows map to. The in-memory tables in this demo follow it column for column; the primary key is the idempotency key that makes replays safe.</p>
              <pre className="page" data-testid="ddl">{model?.ddl ?? "loading..."}</pre>
              <h3>Query tuning, measured on your run</h3>
              {model?.timing ? (
                <table data-testid="timing">
                  <tbody>
                    <tr><th>Query</th><td className="mono sm">{model.timing.query}</td></tr>
                    <tr><th>Full scan</th><td>{n(model.timing.scanRowsExamined)} rows examined, {model.timing.scanMs} ms</td></tr>
                    <tr><th>With index (category, amount)</th><td>{n(model.timing.indexRowsExamined)} rows examined, {model.timing.indexMs} ms</td></tr>
                    <tr><th>Same answer</th><td>{model.timing.matches >= 0 ? <span className="b ok">yes, {n(model.timing.matches)} rows</span> : <span className="b bad">no</span>}</td></tr>
                    <tr><th>Speed-up</th><td><b>{n(model.timing.speedup)}x</b> <span className="dim sm">(timings are this server&apos;s, averaged over 40 repeats)</span></td></tr>
                  </tbody>
                </table>
              ) : <p className="dim">Run an ingest first; the comparison uses the stored rows.</p>}
              <h3>Changing a column on live data</h3>
              <ol className="sm">{model?.migration.map((m) => <li key={m}>{m}</li>)}</ol>
            </>
          )}

          {tab === "room" && run && (
            <>
              <p className="sm dim">Nothing is readable until a run has passed the gate and been released. Then a lab reads only with a grant, and every attempt lands in the audit log.</p>
              <div className="chips">
                <button disabled={run.status !== "complete" || run.released || !!busy} onClick={() => act("release", { action: "release" })}>1. Release the dataset</button>
                <button onClick={() => read("lab_reviewer", "lab-a")}>2. Read as lab-a (no grant yet)</button>
                <button onClick={async () => { const r = await post("/api/rows", { role: "analyst", who: "analyst-1", visitor }); setRowsMsg(r.ok ? "200: analyst-1 granted lab-a read access" : `${r.status}: ${(await r.json()).detail}`); setAudit(await (await fetch("/api/audit")).json()); }}>3. Analyst grants lab-a</button>
                <button onClick={() => read("lab_reviewer", "lab-a")}>4. Read as lab-a</button>
                <button onClick={() => read("lab_reviewer", "lab-a", "raw")}>5. Ask for the raw layer</button>
              </div>
              {run.status === "blocked" && <p className="nf sm">This run is blocked, so it cannot be released. Run step 1 of the guided path again.</p>}
              {rowsMsg && <div className={`banner ${rowsMsg.startsWith("200") ? "pass" : "fail"}`} data-testid="roomMsg">{rowsMsg}</div>}
              {rows && (
                <table>
                  <thead><tr><th>record</th><th>subject token</th><th>born</th><th>zip3</th><th>category</th><th>amount</th><th>scrubbed note</th></tr></thead>
                  <tbody>{rows.rows.map((r) => <tr key={r.record_id}><td className="mono">{r.record_id}</td><td className="mono sm">{r.subject}</td><td>{r.dob_year}</td><td>{r.zip3}</td><td>{r.category}</td><td>{r.amount}</td><td className="sm">{r.note}</td></tr>)}</tbody>
                </table>
              )}
              <h3>Audit log</h3>
              <div className={`banner ${audit?.ok ? "pass" : "fail"}`} data-testid="chain">
                {audit?.ok ? `Hash chain intact, ${audit?.total ?? 0} entries` : `Chain broken at entry ${audit?.brokenAt}`}
              </div>
              <button onClick={async () => { const j = await (await fetch("/api/audit", { method: "POST" })).json(); setTamper(j.ok ? "not detected" : `Edited entry ${j.editedSeq} in a copy: the chain breaks at entry ${j.brokenAt}.`); }}>Tamper with an entry (in a copy)</button>
              {tamper && <span className="b warn" data-testid="tamper">{tamper}</span>}
              <table className="sm">
                <thead><tr><th>#</th><th>actor</th><th>action</th><th>detail</th></tr></thead>
                <tbody>{audit?.entries.slice(-10).map((e) => <tr key={e.seq}><td>{e.seq}</td><td>{e.actor}</td><td className="mono">{e.action}</td><td>{e.detail}</td></tr>)}</tbody>
              </table>
            </>
          )}
        </div>
      </main>
    </>
  );
}
