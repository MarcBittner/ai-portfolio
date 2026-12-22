import { useEffect, useState } from "react";
import type { Analysis } from "../../src/analyze";
import type { Note } from "../../src/note";

type Data = Analysis & { runs: { id: number }[] };
interface Ingest { accepted: number; inserted: number; updated: number; rejected: { line: number; reason: string }[] }

const SAMPLE_CSV = "serial,feature,value\nTS-1045,GROOVE_DEPTH,5.22\nTS-1045,PLATE_THICKNESS,37.82\nTS-9999,GROOVE_DEPTH,5.2\nTS-1042,GROOVE_DEPTH,0.204 in";

async function call<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const data = await res.json().catch(() => ({ error: `server answered ${res.status}` }));
  if (!res.ok) throw new Error(data.error ?? `server answered ${res.status}`);
  return data as T;
}

function TubeSheet({ d }: { d: Data }) {
  const thin = d.ligaments.flatMap((l) => [l.a, l.b]);
  const isThin = (h: { x: number; y: number }) => thin.some((t) => t.x === h.x && t.y === h.y);
  const moved = new Set(d.holeChanges.moved.map((m) => `${m.to.x},${m.to.y}`));
  return (
    <svg viewBox="-140 -140 280 280" role="img" aria-label="Tube sheet, revision B">
      <circle r="130" className="outline" />
      {d.holes.map((h, i) => (
        <circle key={i} cx={h.x} cy={-h.y} r={h.dia / 2} className={isThin(h) ? "hole thin" : moved.has(`${h.x},${h.y}`) ? "hole moved" : "hole"} />
      ))}
      {d.holeChanges.moved.map((m, i) => (
        <g key={i}>
          <circle cx={m.from.x} cy={-m.from.y} r={m.from.dia / 2} className="ghost" />
          <line x1={m.from.x} y1={-m.from.y} x2={m.to.x} y2={-m.to.y} className="arrow" />
        </g>
      ))}
    </svg>
  );
}

const n = (v: number, p = 2) => v.toFixed(p);

export function App() {
  const [d, setD] = useState<Data>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState<Note>();
  const [csv, setCsv] = useState(SAMPLE_CSV);
  const [ingest, setIngest] = useState<Ingest>();
  const [dxf, setDxf] = useState("");

  const load = async () => setD(await call<Data>("/api/analysis"));
  const act = (name: string, work: () => Promise<void>) => async () => {
    setBusy(name);
    setError("");
    try { await work(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    setBusy("");
  };
  useEffect(() => { void act("load", async () => { await load(); setDxf((await call<{ B: string }>("/api/drawings")).B); })(); }, []);

  if (!d) return <main><p>{error || "Reading the drawings…"}</p></main>;
  const held = d.parts.filter((p) => p.disposition !== "pass");
  const newly = d.parts.filter((p) => p.newFails.length && !p.failsA.length);

  return (
    <main>
      <header>
        <h1>Drawing revision impact check</h1>
        <p>Engineering released revision {d.revB} of a heat exchanger tube sheet. Which parts already made no longer pass, and what does the shop do with each?</p>
        <p className="muted">Invented drawings, serial numbers and inspection data. Visitors share them.</p>
        <button onClick={act("reset", async () => { await call("/api/reset", {}); setNote(undefined); setIngest(undefined); setDxf((await call<{ B: string }>("/api/drawings")).B); await load(); })}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      <section className="stats">
        <div><b>{held.length} of {d.parts.length}</b><span>tube sheets held at rev {d.revB}</span></div>
        <div><b>{newly.length}</b><span>passed rev {d.revA}, fail rev {d.revB}</span></div>
        <div><b>{d.ligaments.length}</b><span>ligaments under {d.ligamentLimit} mm on the new drawing</span></div>
      </section>

      <section className="split">
        <div>
          <h2>What changed on the drawing</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Callout</th><th>Rev {d.revA}</th><th>Rev {d.revB}</th></tr></thead>
              <tbody>{d.callouts.map((c) => <tr key={c.key} className={c.changed ? "changed" : ""}><td>{c.name}</td><td>{c.before}</td><td>{c.after}</td></tr>)}</tbody>
            </table>
          </div>
          <p>Holes: {d.holeChanges.added.length} added, {d.holeChanges.removed.length} removed, {d.holeChanges.moved.length} moved.</p>
          {d.ligaments.length > 0 && <p className="warn">Return to design: the wall between two holes is {d.ligaments[0]!.gap} mm at largest hole size, under the {d.ligamentLimit} mm the drawing requires.</p>}
        </div>
        <figure>
          <TubeSheet d={d} />
          <figcaption>Rev {d.revB}. Orange: moved. Red: wall too thin. Dashed: where it was.</figcaption>
        </figure>
      </section>

      <section>
        <h2>Parts and what to do with them</h2>
        <div className="scroll">
          <table className="parts">
            <thead><tr><th>Serial</th><th>Stage</th><th>Rev {d.revA}</th><th>Rev {d.revB}</th><th>Disposition</th><th>Why</th></tr></thead>
            <tbody>
              {d.parts.map((p) => (
                <tr key={p.serial}>
                  <td>{p.serial}</td><td>{p.stage}</td>
                  <td>{p.failsA.length ? "fails" : "passes"}</td><td>{p.failsB.length ? "fails" : "passes"}</td>
                  <td><span className={`tag ${p.disposition === "pass" ? "ok" : p.disposition === "rework" ? "rework" : "review"}`}>{p.disposition}</span></td>
                  <td className="why">{p.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <button className="primary" disabled={busy === "note"} onClick={act("note", async () => setNote(await call<Note>("/api/note", {})))}>{busy === "note" ? "Drafting…" : "Draft change note"}</button>
        {note && (
          <div className="note">
            <p className="muted">{note.source === "model" ? `Written by a language model (${note.label}) and checked: every held serial and new value is present.` : `Plain template${note.rejected ? `, because the model draft was not used: ${note.rejected}` : ` (${note.label})`}.`}</p>
            <pre>{note.text}</pre>
          </div>
        )}
      </section>

      <section>
        <h2>Gasket stack-up at the cover joint</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Squeeze, mm (needs 2.00 to 3.00)</th><th>Nominal</th><th>Worst case</th><th>Statistical (RSS)</th><th>Verdict</th></tr></thead>
            <tbody>
              {([[d.revA, d.stack.a], [d.revB, d.stack.b]] as const).map(([rev, s]) => (
                <tr key={rev}><td>Rev {rev}</td><td>{n(s.nominal)}</td><td>{n(s.worstMin)} to {n(s.worstMax)}</td><td>{n(s.rssMin)} to {n(s.rssMax)}</td>
                  <td>{s.verdict === "ok" ? "holds in the worst case" : s.verdict === "rss only" ? "holds statistically only" : "does not hold"}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <h2>Can the machine hold the new tolerance?</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Feature</th><th>Readings</th><th>Mean, mm</th><th>Sigma</th><th>Cpk rev {d.revA}</th><th>Cpk rev {d.revB}</th></tr></thead>
            <tbody>{d.capability.map((c) => (
              <tr key={c.key}><td>{d.callouts.find((x) => x.key === c.key)!.name}</td><td>{c.n}</td><td>{n(c.mean, 3)}</td><td>{n(c.sigma, 3)}</td><td>{n(c.cpkA)}</td><td className={c.cpkB < 1.33 ? "warn" : ""}>{n(c.cpkB)}</td></tr>
            ))}</tbody>
          </table>
        </div>
        <p className="muted">Cpk under 1.33 is marked.</p>
      </section>

      <section>
        <h2>Load inspection readings</h2>
        <label htmlFor="csv">CSV: serial,feature,value in mm</label>
        <textarea id="csv" rows={6} value={csv} onChange={(e) => setCsv(e.target.value)} />
        <button disabled={busy === "csv"} onClick={act("csv", async () => { setIngest(await call<Ingest>("/api/measurements", { csv })); setNote(undefined); await load(); })}>Load readings</button>
        {ingest && (
          <div>
            <p>{ingest.accepted} accepted ({ingest.inserted} new, {ingest.updated} changed), {ingest.rejected.length} rejected.</p>
            <ul>{ingest.rejected.map((r) => <li key={r.line}>Line {r.line}: {r.reason}</li>)}</ul>
          </div>
        )}
      </section>

      <section>
        <h2>Try your own revision</h2>
        <label htmlFor="dxf">Revision {d.revB} drawing (ASCII DXF). Edit a callout such as GROOVE_DEPTH, then check.</label>
        <textarea id="dxf" rows={8} value={dxf} onChange={(e) => setDxf(e.target.value)} spellCheck={false} />
        <button onClick={act("dxf", async () => { setD(await call<Data>("/api/drawings/b", { dxf })); setNote(undefined); })}>Check this drawing</button>
      </section>

      <section>
        <h2>Pipeline timing, last run</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Stage</th><th>Items</th><th>ms</th></tr></thead>
            <tbody>{d.timings.map((t) => <tr key={t.stage}><td>{t.stage}</td><td>{t.items}</td><td>{t.ms}</td></tr>)}</tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
