import { useEffect, useState } from "react";
import type { Check, Status } from "./types";
import { STATUS, count, scale } from "./view";

export function Badge({ status }: { status: Status }) {
  const s = STATUS[status];
  return <span className={`badge ${s.tone}`}><i aria-hidden="true">{s.mark}</i>{s.text}</span>;
}

/** A number that is sent when the reader leaves the field or presses Enter, not on every key. */
export function NumberField({ label, value, step = 1, min = 0, onSave, hint }: {
  label: string; value: number; step?: number; min?: number; hint?: string; onSave: (n: number) => Promise<boolean>;
}) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const commit = async () => {
    const n = Number(text);
    if (text.trim() === "" || !Number.isFinite(n)) return setText(String(value));
    if (n !== value && !(await onSave(n))) setText(String(value));
  };
  return (
    <label className="field">
      <span>{label}</span>
      <input type="number" inputMode="decimal" min={min} step={step} value={text} onChange={(e) => setText(e.target.value)}
        onBlur={commit} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
      {hint && <small>{hint}</small>}
    </label>
  );
}

const VERDICT = { holds: ["✓", "Holds", "good"], worse: ["✕", "Worse", "bad"], unclear: ["?", "Cannot tell", "warn"], same: ["✓", "Reference", "quiet"] };
const signed = (n: number) => `${n > 0 ? "+" : ""}${n.toFixed(1)}`;

/** Change against the reference: the dot is what was measured, the bar is where the true change can lie. */
export function Proof({ checks }: { checks: Check[] }) {
  const plotted = checks.some((c) => c.low !== undefined);
  const x = scale(checks.flatMap((c) => (c.low === undefined ? [] : [c.low, c.high!, -c.margin!])));
  return (
    <div className="scroll">
      {plotted && <p className="why key">Bar: where the true change can lie. Dashed line: the most it may drop.</p>}
      <table className="proof">
        <thead><tr>
          <th>Test cases from</th><th className="num">Cases</th><th className="num">Reference</th><th className="num">This setup</th>
          {plotted && <><th className="num">Change, points</th><th className="plot">Where the true change can lie; dashed line is the most it may drop</th></>}<th>Answer</th>
        </tr></thead>
        <tbody>
          {checks.map((c) => {
            const [mark, word, tone] = VERDICT[c.verdict];
            return (
              <tr key={c.name}>
                <th scope="row">{c.name}</th><td className="num" data-label="Cases">{count(c.cases)}</td>
                <td className="num" data-label="Reference">{c.before.toFixed(1)}%</td><td className="num" data-label="This setup">{c.after.toFixed(1)}%</td>
                {plotted && <>
                  <td className="num" data-label="Change, points">{signed(c.change!)}</td>
                  <td className="plot">
                    <div className="track" title={`${c.name}: ${signed(c.change!)} points, between ${signed(c.low!)} and ${signed(c.high!)}. Allowed drop ${c.margin}.`}>
                      <span className="zero" style={{ left: `${x(0)}%` }} />
                      <span className="limit" style={{ left: `${x(-c.margin!)}%` }} />
                      <span className={`range ${tone}`} style={{ left: `${x(c.low!)}%`, width: `${x(c.high!) - x(c.low!)}%` }} />
                      <span className={`dot ${tone}`} style={{ left: `${x(c.change!)}%` }} />
                    </div>
                  </td>
                </>}
                <td className="verdict"><span className={`badge ${tone}`}><i aria-hidden="true">{mark}</i>{word}</span></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
