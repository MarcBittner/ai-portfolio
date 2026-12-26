import { useEffect, useMemo, useState } from "react";
import { current, ms, type Advice, type Fix, type Limits, type Verdict } from "../engine/advice";
import type { Report } from "../engine/diagnose";
import { replay, type Outcome, type Protect } from "../engine/replay";

const n = (x: number) => Math.round(x).toLocaleString("en-US");
const WORDS: Record<Verdict, string> = { works: "✓ Works", late: "Too late", better: "Helps, not enough", same: "✕ No help", worse: "✕ Worse" };

export const frames = (o: Outcome) => (o.picture ? `${n(o.picture.shown)} of ${n(o.picture.frames)}` : "not readable");

export function NumberField({ label, unit, value, min, max, step = 1, onChange }: { label: string; unit: string; value: number; min: number; max: number; step?: number; onChange: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  // The same value can be set in two places on the page.
  useEffect(() => setText((t) => (Number(t) === value ? t : String(value))), [value]);
  const parsed = Number(text);
  const ok = text.trim() !== "" && Number.isFinite(parsed) && parsed >= min && parsed <= max;
  return (
    <label className="field">
      <span>{label}</span>
      <span className="unit">
        <input type="number" inputMode="numeric" min={min} max={max} step={step} value={text} aria-invalid={!ok}
          onChange={(e) => {
            setText(e.target.value);
            const v = Number(e.target.value);
            if (e.target.value.trim() !== "" && Number.isFinite(v) && v >= min && v <= max) onChange(v);
          }} />
        {unit}
      </span>
      {!ok && <em>{n(min)} to {n(max)}. Still using {n(value)}.</em>}
    </label>
  );
}

export function Fixes({ r, list, advice, limits, setLimits, onNext }: { r: Report; list: Fix[]; advice: Advice; limits: Limits; setLimits: (l: Limits) => void; onNext?: () => void }) {
  return (
    <section id="fixes" className="card">
      <h2>What each usual fix would do on this link</h2>
      <p className="lead">
        The app sends the captured feed again, with the change, over a model of the link with the limits it just measured. It is a prediction. The next capture is the proof.
        {r.scatter > 0 && " Scattered losses are drawn at random at the measured share, so frame counts can differ a little."}
      </p>
      <div className="fields">
        <NumberField label="Round trip" unit="ms" value={limits.rttMs} min={1} max={5000} onChange={(rttMs) => setLimits({ ...limits, rttMs, rttGuessed: false })} />
        <NumberField label="Longest delay the operator accepts" unit="ms" value={limits.maxDelayMs} min={0} max={20000} step={100} onChange={(maxDelayMs) => setLimits({ ...limits, maxDelayMs })} />
      </div>
      <div className="scroll">
        <table className="cards">
          <thead><tr><th>Change</th><th>Result</th><th>Frames shown</th><th>Packets lost</th><th>Load, kbit/s</th><th>Why</th></tr></thead>
          <tbody>
            {list.map((f) => (
              <tr key={f.id} className={advice.fix?.id === f.id ? "pick" : ""}>
                <td><b>{f.label}</b></td>
                <td><span className={`verdict ${f.verdict}`}>{f.verdict === "works" && r.finding === "size" && f.outcome.beyondRate ? "✓ Fits, rate unproven" : WORDS[f.verdict]}</span></td>
                <td className="num" data-label="Frames shown">{frames(f.outcome)}</td>
                <td className="num" data-label="Packets lost">{f.outcome.lostPct.toFixed(1)}%</td>
                <td className="num" data-label="Load, kbit/s">{n(f.outcome.loadKbps)}</td>
                <td className="why">{f.why}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {advice.fix ? <p className="call"><b>Do this:</b> {advice.change} {advice.leave}</p> : <p className="call"><b>No fix on this link:</b> {advice.change} {advice.leave}</p>}
      {onNext && <p className="row"><button type="button" className="primary" onClick={onNext}>Write the change sheet</button></p>}
      <OwnMix r={r} limits={limits} />
    </section>
  );
}

function OwnMix({ r, limits }: { r: Report; limits: Limits }) {
  const now = current(r);
  const [bitrate, setBitrate] = useState(100);
  const [packet, setPacket] = useState(now.packet);
  const [protect, setProtect] = useState<Protect>(now.protect);
  const [latencyMs, setLatency] = useState(Math.round(now.latencyMs || Math.min(5000, Math.max(120, 4 * limits.rttMs))));
  const o = useMemo(() => replay(r, { bitrate: bitrate / 100, packet, protect, latencyMs }, limits.rttMs), [r, bitrate, packet, protect, latencyMs, limits.rttMs]);
  const same = bitrate === 100 && packet === now.packet && protect === now.protect && (protect !== "resend" || latencyMs === now.latencyMs);
  const doubts = [
    o.beyondRate && "This link has not been seen to carry that much traffic, so the load itself is a risk.",
    o.beyondSize && "No packet that large has been seen to pass.",
  ].filter(Boolean);
  return (
    <div className="mix">
      <h3>Try your own settings</h3>
      <div className="fields">
        <NumberField label="Bitrate" unit="% of today's" value={bitrate} min={5} max={300} onChange={setBitrate} />
        <NumberField label="Largest packet" unit="bytes" value={packet} min={300} max={9000} onChange={setPacket} />
        <label className="field"><span>Protection</span>
          <select value={protect} onChange={(e) => setProtect(e.target.value as Protect)}>
            <option value="none">None</option><option value="resend">Resend (SRT)</option><option value="parity">Parity (FEC 10 × 5)</option>
          </select>
        </label>
        {protect === "resend" && <NumberField label="SRT buffer" unit="ms" value={latencyMs} min={20} max={20000} step={20} onChange={setLatency} />}
      </div>
      <p className="answer" aria-live="polite">
        {same ? <>These are today's settings. Change one to see the effect.</> : <>
        <b>{o.picture ? `${frames(o)} frames shown` : `${(100 - o.lostPct).toFixed(1)}% of packets arrive`}</b>, {o.lostPct.toFixed(1)}% of packets lost, {n(o.loadKbps)} kbit/s on the link
        {o.delayMs > 0 && `, ${ms(o.delayMs)} added delay`}. {doubts.join(" ")}
        </>}
      </p>
    </div>
  );
}
