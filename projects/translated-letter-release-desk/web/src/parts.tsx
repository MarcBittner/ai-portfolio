import { useEffect, useId, useState } from "react";
import { percent } from "./rules";
import type { Evidence, Stakes, Verdict } from "./types";

export const num = (n: number) => n.toLocaleString("en-US");
export const count = (n: number, one: string, many = `${one}s`) => `${num(n)} ${n === 1 ? one : many}`;
export const hours = (h: number) => `${num(Math.round(h * 10) / 10)} h`;
export const streamLink = (id: string) => `#/letter/${encodeURIComponent(id)}`;
export const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

export const VERDICTS: Record<Verdict, [string, string]> = {
  stopped: ["■", "Stopped"], hand: ["✕", "No AI drafts"], read: ["●", "Read each one"], spot: ["✓", "Spot check"],
};
export const STAKES: Record<Stakes, string> = { rights: "decides about benefits", action: "asks the resident to act", information: "information only" };

export const Chip = ({ verdict }: { verdict: Verdict }) => (
  <span className={`chip ${verdict}`}><b aria-hidden="true">{VERDICTS[verdict][0]}</b> {VERDICTS[verdict][1]}</span>
);

export function NumberField({ label, value, low, high, onChange, unit, decimals = false, hideLabel = false }: {
  label: string; value: number; low: number; high: number; onChange: (n: number) => void; unit?: string; decimals?: boolean; hideLabel?: boolean;
}) {
  const [text, setText] = useState(String(value));
  const id = useId();
  const read = (t: string) => {
    const ok = (decimals ? /^\d{1,7}([.,]\d{1,2})?$/ : /^\d{1,7}$/).test(t.trim());
    const n = ok ? +t.trim().replace(",", ".") : NaN;
    return n >= low && n <= high ? n : null;
  };
  const bad = read(text) === null;
  useEffect(() => setText((t) => (read(t) === value ? t : String(value))), [value]);
  return (
    <div className="field">
      <label htmlFor={id} className={hideLabel ? "hidden" : undefined}>{label}</label>
      <span className="with-unit">
        <input id={id} inputMode="decimal" value={text} aria-invalid={bad} aria-describedby={bad ? `${id}-e` : undefined}
          onChange={(e) => { setText(e.target.value); const n = read(e.target.value); if (n !== null) onChange(n); }}
          onBlur={() => setText(String(value))} />
        {unit && <span>{unit}</span>}
      </span>
      {bad && <small className="error" id={`${id}-e`}>{decimals ? "A number" : "A whole number"} from {num(low)} to {num(high)}. Still using {num(value)}.</small>}
    </div>
  );
}

/** The range of error shares that fits the log, against the limit. */
export function Range({ evidence, limit, limitName }: { evidence: Evidence; limit: number; limitName: string }) {
  const { worst, best, counted, serious } = evidence;
  const top = Math.min(1, Math.max(limit * 2.5, Math.min(worst * 1.15, limit * 8)));
  const x = (p: number) => `${Math.min(100, (100 * p) / top)}%`;
  const seen = counted ? serious / counted : 0;
  return (
    <figure className="range">
      <figcaption>Share of drafts with a serious error. The bar covers every share that fits the reads, with 95% confidence.</figcaption>
      <div className="axis" role="img" aria-label={counted ? `Seen ${percent(seen)}, could be as high as ${percent(worst)}, line at ${percent(limit)}` : "No reads yet, so every share is possible"}>
        <i className={`span ${worst <= limit ? "inside" : "over"}`} style={{ left: x(best), width: `calc(${x(worst)} - ${x(best)})` }} />
        {counted > 0 && <i className="seen" style={{ left: x(seen) }} />}
        <i className="limit" style={{ left: x(limit) }} />
        <small className="limit-name" style={{ left: x(limit) }}>{limitName} {percent(limit)}</small>
        <small className="zero">0%</small>
      </div>
      <p className="note">{counted ? <>Seen: {percent(seen)}. Could be as high as <b>{percent(worst)}</b>.</> : "No reads count yet, so nothing can be said."}</p>
    </figure>
  );
}
