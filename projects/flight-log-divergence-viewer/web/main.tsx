import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import type { analyze } from "../src/analyze";
import type { Telemetry } from "../src/log";

type Result = ReturnType<typeof analyze> & { telemetry: Telemetry[]; problems: string[] };
type Config = {
  scenarios: Record<string, { title: string; blurb: string }>;
  axes: Record<string, { label: string; unit: string; tolerance: number }>;
  detectors: Record<string, { note: string }>;
};
type Debrief = { by: "model" | "rules"; note: string; why: string; rejected?: string };
type Card = { ships: boolean; failing: string[]; rows: { title: string; correct: number; total: number; medianDelay: number | null }[] };

const clock = (t: number) => `T+${String(Math.floor(t / 60)).padStart(2, "0")}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
const get = async (path: string) => (await fetch(path)).json();
const post = async (path: string, body: unknown) => {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error);
  return d;
};

const W = 1000, LEFT = 112, H = 92;
const TRACKS = [
  { key: "alt", label: "Altitude", unit: "m" },
  { key: "speed", label: "Airspeed", unit: "m/s" },
  { key: "heading", label: "Heading", unit: "deg" },
  { key: "motorTemp", label: "Motor temp", unit: "C" },
  { key: "rssi", label: "Link signal", unit: "dBm" },
] as const;

function Timeline({ r, config, cursor, setCursor }: { r: Result; config: Config; cursor: number; setCursor: (t: number) => void }) {
  const end = r.telemetry.at(-1)!.t || 1;
  const x = (t: number) => LEFT + (t / end) * (W - LEFT - 8);
  const sample = r.telemetry.reduce((a, b) => (Math.abs(b.t - cursor) < Math.abs(a.t - cursor) ? b : a));
  const index = r.telemetry.indexOf(sample);
  const total = TRACKS.length * H + 40;
  const move = (e: React.MouseEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const t = (((e.clientX - box.left) / box.width) * W - LEFT) / (W - LEFT - 8);
    setCursor(Math.round(Math.max(0, Math.min(1, t)) * end));
  };
  return (
    <svg viewBox={`0 0 ${W} ${total}`} className="timeline" onClick={move} role="img" aria-label="Flight timeline">
      {TRACKS.map((track, i) => {
        const values = r.telemetry.map((s) => s[track.key]);
        const expected = (r.expected as Record<string, number[]>)[track.key];
        const tol = config.axes[track.key]?.tolerance ?? 0;
        const all = expected ? values.concat(expected.map((v) => v + tol), expected.map((v) => v - tol)) : values;
        let lo = all.reduce((a, b) => Math.min(a, b)), hi = all.reduce((a, b) => Math.max(a, b));
        if (track.key === "rssi") [lo, hi] = [Math.min(lo, -115), Math.max(hi, -40)];
        const y = (v: number) => i * H + 10 + (1 - (v - lo) / (hi - lo || 1)) * (H - 22);
        const path = (vs: number[]) => vs.map((v, n) => `${n ? "L" : "M"}${x(r.telemetry[n].t).toFixed(1)},${y(v).toFixed(1)}`).join("");
        const band = expected
          ? path(expected.map((v) => v + tol)) + expected.map((_, n) => expected.length - 1 - n).map((n) => `L${x(r.telemetry[n].t).toFixed(1)},${y(expected[n] - tol).toFixed(1)}`).join("") + "Z"
          : "";
        return (
          <g key={track.key}>
            <line x1={0} x2={W} y1={i * H + 2} y2={i * H + 2} className="rule" />
            <text x={6} y={i * H + 26} className="name">{track.label}</text>
            <text x={6} y={i * H + 44} className="value">{values[index]} {track.unit}</text>
            {expected && <text x={6} y={i * H + 60} className="want">want {Math.round(expected[index])}</text>}
            {expected && <path d={band} className="band" />}
            <path d={path(values)} className="actual" />
          </g>
        );
      })}
      {r.events.filter((e) => e.type !== "divergence").map((e) => (
        <g key={e.id}>
          <line x1={x(e.t)} x2={x(e.t)} y1={0} y2={TRACKS.length * H} className={`mark ${e.type}`} />
          <text x={x(e.t)} y={TRACKS.length * H + 14 + (e.type === "command" ? 0 : 15)} className={`tag ${e.type}`}>{e.id}</text>
        </g>
      ))}
      {r.first && (
        <g>
          <rect x={x(r.first.t)} y={0} width={Math.max(0, W - 8 - x(r.first.t))} height={TRACKS.length * H} className="after" />
          <line x1={x(r.first.t)} x2={x(r.first.t)} y1={0} y2={TRACKS.length * H} className="first" />
          <text x={x(r.first.t) + 5} y={12} className="firstlabel">first divergence {clock(r.first.t)}</text>
        </g>
      )}
      <line x1={x(sample.t)} x2={x(sample.t)} y1={0} y2={TRACKS.length * H} className="cursor" />
    </svg>
  );
}

function App() {
  const [config, setConfig] = useState<Config>();
  const [flight, setFlight] = useState("motor-derate");
  const [log, setLog] = useState("");
  const [detector, setDetector] = useState("sustained");
  const [result, setResult] = useState<Result>();
  const [cursor, setCursor] = useState(0);
  const [note, setNote] = useState<Debrief>();
  const [card, setCard] = useState<Card>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const latest = useRef(0);

  const run = async (source: string, d: string) => {
    const mine = ++latest.current;
    setError("");
    setNote(undefined);
    try {
      const r: Result = await post("/api/analyze", { log: source, detector: d });
      if (mine !== latest.current) return;
      setResult(r);
      setCursor(r.first?.t ?? 0);
    } catch (e) {
      if (mine !== latest.current) return;
      setResult(undefined);
      setError((e as Error).message);
    }
  };
  const load = async (name: string) => {
    setFlight(name);
    const mine = ++latest.current;
    const { log } = await get(`/api/sample?scenario=${name}`);
    if (mine !== latest.current) return;
    setLog(log);
    await run(log, detector);
  };
  useEffect(() => {
    get("/api/config").then(setConfig);
    load("motor-derate");
  }, []);
  useEffect(() => {
    get(`/api/scorecard?detector=${detector}`).then(setCard);
  }, [detector]);

  if (!config) return <main>Loading…</main>;
  const explain = async () => {
    setBusy(true);
    try {
      setNote(await post("/api/debrief", { log }));
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };

  return (
    <main>
      <h1>Flight test log viewer</h1>
      <p>Telemetry, operator commands and faults on one timeline, with the first moment the aircraft stopped doing what it was told. All flights are synthetic.</p>
      <div className="row">
        {Object.entries(config.scenarios).map(([key, s]) => (
          <button key={key} className={flight === key ? "on" : ""} onClick={() => load(key)}>{s.title}</button>
        ))}
      </div>
      <p className="muted">{config.scenarios[flight]?.blurb ?? "Your own log."}</p>
      {error && <div className="flag bad">{error}</div>}
      {result && (
        <>
          <div className={`finding ${result.first ? "bad" : "good"}`} data-testid="finding">{result.summary}</div>
          {result.problems.map((p) => <div key={p} className="flag">{p}</div>)}
          {result.telemetry.length > 0 && <Timeline r={result} config={config} cursor={cursor} setCursor={setCursor} />}
          <p className="muted">Shaded band: what was commanded, plus or minus tolerance. Black line: what was measured. Click the chart or an event to read the values at that moment.</p>
          <div className="columns">
            <section>
              <h2>Events</h2>
              <table>
                <tbody>
                  {result.events.map((e) => (
                    <tr key={e.id} className={`${e.type} ${result.before.some((b) => b.id === e.id) ? "near" : ""}`} onClick={() => setCursor(e.t)}>
                      <td>{clock(e.t)}</td><td>{e.id}</td><td>{e.text}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="muted">Highlighted rows happened in the 60 seconds before the divergence. That is timing, not proof of cause.</p>
            </section>
            <section>
              <h2>Debrief note</h2>
              <button className="primary" disabled={busy} onClick={explain}>{busy ? "Asking the model (up to a minute)…" : "Draft with AI"}</button>
              {note && (
                <div className="note" data-testid="note">
                  <b>{note.by === "model" ? "Model note" : "Rules summary"}</b>
                  <p>{note.note}</p>
                  <p className="muted">{note.why}</p>
                  {note.rejected && <details><summary>See the rejected text</summary><p>{note.rejected}</p></details>}
                </div>
              )}
              <p className="muted">The model never decides what diverged. It only words the findings, and its note is thrown out if it cites an event that is not there or states a number that is not in the log.</p>
            </section>
          </div>
        </>
      )}
      <h2>Should this detector ship?</h2>
      <div className="row">
        {Object.entries(config.detectors).map(([key, d]) => (
          <button key={key} className={detector === key ? "on" : ""} onClick={() => { setDetector(key); run(log, key); }}>{key}: {d.note}</button>
        ))}
      </div>
      {card && (
        <>
          <div className={`flag ${card.ships ? "good" : "bad"}`} data-testid="verdict">{card.ships ? "Ship: every labelled flight is judged correctly." : `Block: wrong on ${card.failing.join(", ")}.`}</div>
          <table>
            <thead><tr><th>Flight type</th><th>Judged correctly</th><th>Median time to flag</th></tr></thead>
            <tbody>
              {card.rows.map((row) => (
                <tr key={row.title}><td>{row.title}</td><td>{row.correct} of {row.total}</td><td>{row.medianDelay === null ? "-" : `${row.medianDelay} s`}</td></tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      <h2>Try your own log</h2>
      <p className="muted">One JSON object per line. Edit a line below, delete an acknowledgement, or paste your own.</p>
      <textarea value={log} spellCheck={false} onChange={(e) => setLog(e.target.value)} />
      <div className="row"><button onClick={() => { setFlight(""); run(log, detector); }}>Analyze this log</button></div>
      <p className="muted"><a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/flight-log-divergence-viewer">Code and technical details</a></p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
