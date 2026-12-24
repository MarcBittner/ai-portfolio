import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { FilesView } from "./FilesView";
import { Path } from "./Path";
import { ScriptView } from "./Script";
import type { Decisions, Files, Result, Row, Script, Wave } from "./types";
import { SAY, day, firstOpen, headline, stoppedAt } from "./view";

const KEY = "cutover-rehearsal-1";
interface Saved { files: Files; running: Files; decisions: Decisions; wave: number }

function saved(): Saved | null {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s && s.files && s.running ? s : null;
  } catch { return null; }
}

function Days({ row, names }: { row: Row; names: string[] }) {
  return (
    <span className="evidence">
      <span className="days" aria-hidden="true">{row.evidence.days.map((n, k) => <i key={k} className={n ? "on" : ""} title={`${names[k]}: ${n} connections`} />)}</span>
      <span className={row.evidence.kind === "seen" ? "" : "warn"}>{row.evidence.text}</span>
    </span>
  );
}

function Stops({ wave, names }: { wave: Wave; names: string[] }) {
  const [open, setOpen] = useState(wave.stops[0]?.key ?? "");
  return (
    <div className="list">
      {wave.stops.map((r) => (
        <div key={r.key} className={`item ${open === r.key ? "open" : ""}`}>
          <button className="line" aria-expanded={open === r.key} onClick={() => setOpen(open === r.key ? "" : r.key)}>
            <span><b>{r.key}</b><span>{r.if_cut}{r.part ? " (part of the traffic)" : ""}</span><small>{r.owner}</small></span>
            <Days row={r} names={names} />
            <span className="where"><b>Stops at {stoppedAt(r)}</b><span>{r.traces[0]?.why}</span></span>
          </button>
          {open === r.key && <Path traces={r.traces} said={r.traces[0]?.why} />}
        </div>
      ))}
    </div>
  );
}

export function App() {
  const [s, setS] = useState<Saved | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [said, setSaid] = useState<{ title: string; lines: string[] } | null>(null);
  const [script, setScript] = useState<Script | null>(null);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const turn = useRef(0);

  const keep = useCallback((next: Saved) => {
    setS(next);
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* A full or closed store only costs the visitor a reload. */ }
  }, []);

  /** Runs one request at a time; an answer that was overtaken is dropped. */
  const run = useCallback(async (work: (live: () => boolean) => Promise<void>) => {
    const mine = ++turn.current;
    const live = () => mine === turn.current;
    setBusy(true); setError("");
    try { await work(live); } catch (e) { if (live()) setError(e instanceof Error ? e.message : "Something went wrong. Try again."); }
    if (live()) setBusy(false);
  }, []);

  const rehearse = useCallback((next: Saved, first = false) => run(async (live) => {
    const r = await api.rehearse(next.files, next.decisions);
    if (!live()) return;
    setResult(r); setStale(false); setScript(null);
    const wave = first || !r.waves.some((w) => w.number === next.wave) ? firstOpen(r.waves) : next.wave;
    keep({ ...next, wave });
  }), [keep, run]);

  const reset = useCallback(() => run(async (live) => {
    const { files } = await api.sample();
    const r = await api.rehearse(files, {});
    if (!live()) return;
    setResult(r); setStale(false); setScript(null); setSaid(null);
    keep({ files, running: files, decisions: {}, wave: firstOpen(r.waves) });
  }), [keep, run]);

  useEffect(() => {
    const old = saved();
    if (old) { setS(old); void rehearse(old); } else void reset();
  }, [rehearse, reset]);

  const wave = result?.waves.find((w) => w.number === s?.wave) ?? result?.waves[0];

  function decide(key: string, what: string) {
    if (!s) return;
    const decisions = { ...s.decisions };
    if (decisions[key] === what) delete decisions[key]; else decisions[key] = what;
    const next = { ...s, decisions };
    keep(next); void rehearse(next);
  }

  function write() {
    if (!s || !wave) return;
    void run(async (live) => {
      const got = await api.rules(s.files, wave.number, s.decisions);
      const r = await api.rehearse(got.files, s.decisions);
      if (!live()) return;
      setResult(r); setStale(false); setScript(null);
      keep({ ...s, files: got.files });
      setSaid({
        title: got.added.length ? `${got.added.length} rule${got.added.length === 1 ? "" : "s"} written into the draft for wave ${wave.number}` : `No rule to write for wave ${wave.number}`,
        lines: [...got.added.map((a) => `${a.key}. ${a.note}`), ...got.left.map((l) => `Not written for ${l.key}: ${l.why}.`)],
      });
    });
  }

  function showScript() {
    if (!s || !wave) return;
    void run(async (live) => {
      const got = await api.script(s.running, s.files, wave.number);
      if (!live()) return;
      setScript(got);
      requestAnimationFrame(() => document.getElementById("script")?.scrollIntoView({ block: "start" }));
    });
  }

  const missing = wave ? wave.stops.length + wave.strays.filter((x) => x.decision === "keep").length : 0;
  return (
    <main>
      <header>
        <div>
          <h1>Default-deny cutover rehearsal</h1>
          <p>For network engineers who replace &ldquo;inside means trusted&rdquo; with explicit rules, one wave at a time. Each wave takes old broad permits out. This page plays your services and your connection log through the firewalls and cloud security groups first, and shows what would stop.</p>
        </div>
        <button onClick={reset} disabled={busy}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{/[.?!]$/.test(error) ? error : `${error}.`}{result ? " Below is the last result that worked." : ""}</p>}
      {!result && !error && <p role="status">Playing the connection log through the rules…</p>}
      {!result && error && <button className="main" onClick={reset}>Load the sample again</button>}
      {result && wave && s && (
        <div className={busy || stale || error ? "old" : ""}>
          <nav aria-label="Waves">
            {result.waves.map((w) => (
              <button key={w.number} className={`wave ${w.verdict}`} aria-pressed={w === wave} onClick={() => { keep({ ...s, wave: w.number }); setScript(null); setSaid(null); }}>
                <span>Wave {w.number}, {day(w.date)}</span><b>{w.name}</b><em>{SAY[w.verdict]}</em>
              </button>
            ))}
          </nav>
          {stale && <p className="error">The files changed. Press Rehearse these files to see the new result.</p>}
          <section className={`verdict ${wave.verdict}`} aria-live="polite">
            <h2>{headline(wave)}</h2>
            {wave.reasons.length > 0 && <ul>{wave.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
            <p>
              A device nobody logged in to could open {result.doors.open} of {result.doors.tried} server ports today, and {wave.doors.open} after this wave.
            </p>
            <div className="row">
              <button className="main" disabled={busy || stale || !missing} onClick={write}>Write the missing rules</button>
              <button disabled={busy || stale} onClick={showScript}>Show the change script</button>
            </div>
          </section>
          {said && <section className="said" role="status"><h3>{said.title}</h3><ul>{said.lines.map((l) => <li key={l}><code>{l}</code></li>)}</ul></section>}
          {result.down.length > 0 && <p className="error">Already down today, so no wave is blamed for it: {[...new Set(result.down.map((d) => d.name))].join(", ")}. {result.down[0].trace.why}</p>}
          {wave.stops.length > 0 && (
            <section aria-label="What would stop">
              <h2>What would stop</h2>
              <p className="note">Log: {result.log.days} days, {result.log.from} to {result.log.to}. One square is one day. Press a row to follow its traffic.</p>
              <Stops key={wave.number} wave={wave} names={result.log.names} />
            </section>
          )}
          {wave.strays.length > 0 && (
            <section aria-label="In use, but on no list">
              <h2>In use, but on no list</h2>
              <p className="note">The log shows this traffic, but no service in the plan explains it. Being seen is not a reason to allow it.</p>
              {wave.strays.map((r) => (
                <div key={r.key} className="item stray">
                  <div className="line">
                    <span><b>{r.key}</b><span>{r.evidence.sessions} connections in the log</span></span>
                    <Days row={r} names={result.log.names} />
                    <span className="row">
                      <button aria-pressed={r.decision === "stop"} disabled={busy} onClick={() => decide(r.key, "stop")}>Let it stop</button>
                      <button aria-pressed={r.decision === "keep"} disabled={busy} onClick={() => decide(r.key, "keep")}>Keep 30 days</button>
                    </span>
                  </div>
                  <Path traces={r.traces} />
                </div>
              ))}
            </section>
          )}
          {script && <ScriptView script={script} />}
          <section aria-label="Rules that stay">
            <h2>Rules that stay in the lists of this wave</h2>
            <ul className="checks">
              {wave.checks.map((c) => <li key={c.name} className={c.ok ? "ok" : "bad"}><b>{c.name}: {c.ok ? "yes" : "no"}</b><span>{c.text}</span>{c.found.map((f) => <code key={f}>{f}</code>)}</li>)}
            </ul>
            <details>
              <summary>{wave.doors.open} server port{wave.doors.open === 1 ? "" : "s"} still open to a device nobody logged in to</summary>
              <p className="note">Tried from the last address of each staff and device segment, without a login, to each server in the plan, on SSH, HTTPS, file shares, SQL Server and remote desktop.</p>
              <ul className="plain">{wave.doors.list.map((d) => <li key={d}>{d}</li>)}</ul>
            </details>
            <details>
              <summary>{wave.works.length} kinds of traffic keep working</summary>
              {wave.works.map((r) => <details key={r.key} className="inner"><summary>{r.key}{r.listed ? "" : " (on no list)"}</summary><p className="note">{r.evidence.text}</p><Path traces={r.traces} /></details>)}
            </details>
            {result.skipped.length > 0 && <details><summary>{result.skipped.length} lines the reader skipped</summary><ul className="plain">{result.skipped.map((x) => <li key={x}>{x}</li>)}</ul></details>}
          </section>
        </div>
      )}
      {s && <FilesView files={s.files} running={s.running} busy={busy}
        onChange={(files) => { keep({ ...s, files }); setStale(true); setSaid(null); setScript(null); }}
        onRun={() => { setSaid(null); void rehearse(s); }}
        onDrop={() => { setSaid(null); void rehearse({ ...s, files: s.running, decisions: {} }); }}
        onRunning={() => { keep({ ...s, running: s.files }); setScript(null); }} />}
      <footer>The company, its network and its traffic are invented. This page connects to no device. A person runs the scripts.</footer>
    </main>
  );
}
