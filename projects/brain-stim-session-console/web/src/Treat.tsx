import { useEffect, useRef, useState } from "react";
import type { Live, Patient } from "./api";
import { Head } from "./Head";
import { PAUSE_MM, position, RESUME_MM } from "./view";

function Bullseye({ x, y, tone }: { x: number; y: number; tone: string }) {
  const clamp = (v: number) => Math.max(-10, Math.min(10, v));
  return (
    <svg viewBox="-12 -12 24 24" className="bullseye" role="img" aria-label="Coil position seen from above the target">
      <circle r={10} className="ring" />
      <circle r={PAUSE_MM} className="ring pause" />
      <circle r={RESUME_MM} className="ring ok" />
      <path d="M-11 0H11M0-11V11" className="axis" />
      <text x={7.2} y={-0.6}>front</text>
      <text x={0.6} y={-8.6}>up</text>
      <circle cx={clamp(x)} cy={-clamp(y)} r={1.2} className={`dot ${tone}`} />
    </svg>
  );
}

const IDLE: Live = { state: "ready", pulses: 0, total: 600, x: 0, y: 0, tilt: 0, offset: 0, pauses: 0, reason: "", guidance: "Connecting…", can_start: false, can_resume: false, error: "", saved: false, events: [] };

export function Treat({ ws, patients, code, choose, saved }: { ws: string; patients: Patient[]; code: string; choose: (c: string) => void; saved: () => void }) {
  const [live, setLive] = useState<Live>(IDLE);
  const [lost, setLost] = useState("");
  const [phq9, setPhq9] = useState("");
  const [attempt, setAttempt] = useState(0);
  const socket = useRef<WebSocket | null>(null);
  const patient = patients.find((p) => p.code === code);

  useEffect(() => {
    setLive(IDLE);
    setLost("");
    let closed = false;
    let wasSaved = false;
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const link = new WebSocket(`${scheme}://${location.host}/ws/session?ws=${encodeURIComponent(ws)}&patient=${code}`);
    link.onmessage = (event) => {
      const next: Live = JSON.parse(event.data);
      // A refusal arrives once; keep it on screen until the next command.
      setLive((old) => ({ ...next, error: next.error || old.error }));
      if (next.saved && !wasSaved) saved();
      wasSaved = next.saved;
    };
    link.onclose = () => !closed && setLost("The link to the device was lost. A running session is stopped and recorded.");
    socket.current = link;
    return () => {
      closed = true;
      link.close();
    };
  }, [ws, code, attempt]);

  const send = (command: string) => {
    setLive((old) => ({ ...old, error: "" }));
    socket.current?.send(JSON.stringify({ command, phq9: phq9 === "" ? null : Number(phq9) }));
  };
  const tone = position(live.offset, live.tilt);
  const active = live.state === "running" || live.state === "paused";
  const over = live.state === "completed" || live.state === "stopped";

  return (
    <section>
      <div className="bar card">
        <label>
          Patient{" "}
          <select value={code} disabled={active} onChange={(e) => choose(e.target.value)}>
            {patients.map((p) => <option key={p.code} value={p.code}>{p.code}, {p.done} of {p.planned} sessions done</option>)}
          </select>
        </label>
        <label>
          PHQ-9 today (0 to 27){" "}
          <input type="number" min={0} max={27} step={1} value={phq9} disabled={live.state !== "ready"} onChange={(e) => setPhq9(e.target.value)} />
        </label>
        {patient && <span className="muted">Intermittent theta burst, 600 pulses, 120% of motor threshold ({patient.motor_threshold}% output)</span>}
      </div>

      <div className={`state card ${live.state} ${live.state === "running" || live.state === "ready" ? tone : ""}`} role="status">
        <strong>{live.state === "paused" ? "PAUSED" : live.state.toUpperCase()}</strong>
        <span>{live.reason || live.guidance}</span>
      </div>
      {(live.error || lost) && <p className="alert">{lost || live.error} {lost && <button onClick={() => setAttempt(attempt + 1)}>Reconnect</button>}</p>}

      <div className="grid">
        <div className="card"><Head x={live.x} y={live.y} tilt={live.tilt} offset={live.offset} /></div>
        <div className="card">
          <div className="readouts">
            <div className={tone}><b>{live.offset.toFixed(1)} mm</b><span>off target</span></div>
            <div className={tone}><b>{Math.abs(live.tilt).toFixed(0)}°</b><span>tilt</span></div>
            <div><b>{live.pulses} / {live.total}</b><span>pulses</span></div>
          </div>
          <progress value={live.pulses} max={live.total} />
          <div className="aim">
            <Bullseye x={live.x} y={live.y} tone={tone} />
            <div>
              <p className="guide">{live.guidance}</p>
              <div className="pad">
                {["up", "back", "forward", "down"].map((d) => <button key={d} className={d} disabled={over} onClick={() => send(d)}>{d[0].toUpperCase() + d.slice(1)}</button>)}
              </div>
              <button disabled={over} onClick={() => send("level")}>Level coil</button>
            </div>
          </div>
          <div className="actions">
            {over ? <button className="primary" onClick={() => { setPhq9(""); send("new"); }}>New session</button> : (
              <>
                {live.state === "paused"
                  ? <button className="primary" disabled={!live.can_resume} onClick={() => send("resume")}>Resume</button>
                  : <button className="primary" disabled={!live.can_start} onClick={() => send("start")}>Start session</button>}
                <button disabled={live.state !== "running"} onClick={() => send("pause")}>Pause</button>
                <button className="danger" disabled={!active} onClick={() => send("stop")}>Stop</button>
                <button onClick={() => send("shift")}>Move patient's head</button>
              </>
            )}
          </div>
          {live.saved && <p className="muted">Session record sealed for upload. See Cloud sync.</p>}
        </div>
      </div>

      <div className="card">
        <h2>Session log</h2>
        {live.events.length === 0 ? <p className="muted">Nothing yet.</p> : (
          <ol className="log">{[...live.events].reverse().map((e, i) => <li key={live.events.length - i}><code>pulse {e.pulse}</code> {e.text}</li>)}</ol>
        )}
      </div>
    </section>
  );
}
