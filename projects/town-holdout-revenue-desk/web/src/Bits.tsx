import { useEffect, useState } from "react";
import type { Analysis } from "./engine";
import type { Estimate } from "./types";
import { CALLS, joined, range, scopeText, signed } from "./words";

/** One shared scale for a set of ranges, with zero in it, so rows can be compared by eye. */
export const scaleOf = (list: Estimate[]) => {
  const all = list.filter((e) => e.state !== "thin");
  const lo = Math.min(0, ...all.map((e) => e.lo)), hi = Math.max(0, ...all.map((e) => e.hi)), pad = (hi - lo || 1) * 0.04;
  return (x: number) => ((x - lo + pad) / (hi - lo + 2 * pad || 1)) * 100;
};

export function RangeBar({ e, at }: { e: Estimate; at: (x: number) => number }) {
  if (e.state === "thin") return <span className="soft">Fewer than 6 pairs</span>;
  const tone = e.state === "win" ? "gain" : e.state === "loss" ? "loss" : "open";
  return (
    <span className="range" title={`Best estimate ${signed(e.mean)} a year, range ${range(e)}`}>
      <span className="track" aria-hidden="true">
        <i className={tone} style={{ left: `${at(e.lo)}%`, width: `${Math.max(0.6, at(e.hi) - at(e.lo))}%` }} />
        <b style={{ left: `${at(0)}%` }} />
        <u className={tone} style={{ left: `${at(e.mean)}%` }} />
      </span>
      <span className="figure"><strong>{signed(e.mean)}</strong><small>{range(e)}</small></span>
    </span>
  );
}

export function SignedBar({ value, max, text = signed(value) }: { value: number; max: number; text?: string }) {
  const w = max ? (Math.abs(value) / max) * 50 : 0;
  return (
    <span className="signed" title={text}>
      <span className="track" aria-hidden="true"><i className={value < 0 ? "loss" : "gain"} style={{ left: `${value < 0 ? 50 - w : 50}%`, width: `${w}%` }} /><b style={{ left: "50%" }} /></span>
      <strong>{text}</strong>
    </span>
  );
}

/** Repeats the call next to a control that changes it, because the call itself is far up the page. */
export function CallNow({ name, a, onSee }: { name: string; a: Analysis; onSee: () => void }) {
  const { kind, scope, value } = a.call;
  return (
    <div className="now"><p role="status">The call for {name} is now <span className={`tag ${kind}`}>{CALLS[kind]}</span>{kind === "ship-part" ? `: ${scopeText(scope)}, worth ${signed(value)} a year` : kind === "no-call" ? "" : joined(`. Shipped everywhere it is worth ${signed(a.whole.mean)} a year`)}.</p>
      <button onClick={onSee}>See the reasons</button></div>
  );
}

interface NumberProps { label: string; unit?: string; value: number; min: number; max: number; whole?: boolean; onChange: (n: number) => void }
/** Keeps what was typed on screen, but passes on only a number inside the limits. */
export function NumberField({ label, unit, value, min, max, whole, onChange }: NumberProps) {
  const [text, setText] = useState(String(value));
  useEffect(() => { setText((t) => (t.trim() !== "" && Number(t) === value ? t : String(value))); }, [value]);
  const parse = (t: string) => { const n = Number(t); return t.trim() !== "" && Number.isFinite(n) && n >= min && n <= max && (!whole || Number.isInteger(n)) ? n : null; };
  const bad = parse(text) === null;
  return (
    <label className="field">
      <span>{label}{unit && ` (${unit})`}</span>
      <input inputMode="decimal" value={text} aria-invalid={bad} onChange={(ev) => { setText(ev.target.value); const n = parse(ev.target.value); if (n !== null) onChange(n); }} onBlur={() => { if (bad) setText(String(value)); }} />
      {bad && <em role="alert">{whole ? "A whole number" : "A number"} from {min.toLocaleString("en-US")} to {max.toLocaleString("en-US")}</em>}
    </label>
  );
}

