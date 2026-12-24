import { useEffect, useState } from "react";
import { place, readNumber } from "./logic";
import type { Bet, BetResult } from "./types";

/** The slide's claim, the measured share with its range, and the bar, on one scale. */
export function Range({ bet, result, start }: { bet: Bet; result: BetResult; start: number }) {
  const at = (v: number) => `${place(v, start)}%`;
  const label = result.cases
    ? `Bar ${bet.bar}%. Slide ${bet.claimed}%. Log ${Math.round(100 * result.rate)}%, range ${Math.round(100 * result.low)} to ${Math.round(100 * result.high)}%.`
    : `Bar ${bet.bar}%. Slide ${bet.claimed}%. No case in the log.`;
  return (
    <div className="range" role="img" aria-label={label}>
      <i className="line" />
      {result.cases > 0 && <>
        <i className="span" style={{ left: at(100 * result.low), width: `${place(100 * result.high, start) - place(100 * result.low, start)}%` }} />
        <i className="dot" style={{ left: at(100 * result.rate) }} />
      </>}
      <i className="claim" style={{ left: at(bet.claimed) }} />
      <i className="bar" style={{ left: at(bet.bar) }} />
    </div>
  );
}

export function NumberField({ label, value, min, max, whole, onChange, bare }: {
  label: string; value: number; min: number; max: number; whole?: boolean; onChange: (v: number) => void; bare?: boolean;
}) {
  const [text, setText] = useState(String(value));
  const [bad, setBad] = useState(false);
  useEffect(() => { setText(String(value)); setBad(false); }, [value]);
  const commit = () => {
    const v = readNumber(text, min, max, whole);
    setBad(v === null);
    if (v !== null && v !== value) onChange(v);
  };
  const input = <input inputMode="decimal" aria-label={bare ? label : undefined} aria-invalid={bad} value={text}
    onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />;
  const hint = bad && <small className="bad">{whole ? "Whole number" : "Number"} from {min.toLocaleString("en-US")} to {max.toLocaleString("en-US")}</small>;
  return bare ? <span className="field">{input}{hint}</span> : <label className="field"><span>{label}</span>{input}{hint}</label>;
}

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setDone("Copied"); } catch { setDone("Select the text to copy it"); }
    setTimeout(() => setDone(""), 2500);
  };
  return <button onClick={copy} aria-live="polite">{done || label}</button>;
}
