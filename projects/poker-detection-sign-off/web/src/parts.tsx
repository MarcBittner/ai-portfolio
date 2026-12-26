import { useEffect, useState } from "react";
import type { Settings } from "./types";
import { parseNumber, share } from "./view";

/** Keeps what is typed, and passes on only numbers in range. */
export function NumberField({ label, value, unit, min = 0, max = 1e12, whole = false, onChange }: {
  label: string; value: number; unit?: string; min?: number; max?: number; whole?: boolean; onChange: (n: number) => void;
}) {
  const [text, setText] = useState(String(value));
  const parsed = parseNumber(text, min, max);
  const good = parsed !== null && (!whole || Number.isInteger(parsed));
  useEffect(() => { if (parseNumber(text, min, max) !== value) setText(String(value)); }, [value]);
  return (
    <label className={good ? "field" : "field bad"}>
      <span>{label}</span>
      <span className="entry">
        <input inputMode="decimal" value={text} maxLength={14} aria-invalid={!good} onChange={(e) => {
          setText(e.target.value);
          const n = parseNumber(e.target.value, min, max);
          if (n !== null && (!whole || Number.isInteger(n)) && n !== value) onChange(n);
        }} onBlur={() => { if (!good) setText(String(value)); }} />
        {unit && <em>{unit}</em>}
      </span>
      {!good && <small>{whole ? "Whole number" : "Number"} from {min} to {max === 1e12 ? "a trillion" : max}</small>}
    </label>
  );
}

/** Proven share on a 0 to 100 track, with the two bars it has to pass. */
export function Scale({ floor, settings }: { floor: number | null; settings: Settings }) {
  const at = (floor ?? 0) * 100;
  const tone = floor === null || at < settings.review_bar ? "low" : at < settings.hold_bar ? "mid" : "high";
  return (
    <span className="scale">
      <b>{floor === null ? "No closed case" : share(floor)}</b>
      <span className="track" aria-hidden="true">
        <i className={tone} style={{ width: `${at}%` }} />
        <u style={{ left: `${settings.review_bar}%` }} /><u style={{ left: `${settings.hold_bar}%` }} />
      </span>
    </span>
  );
}
