import { useEffect, useRef, useState } from "react";
import type { Call, Design, Journey } from "./design";
import { ownReviews } from "./rules";

export function NumField({ label, value, min, max, whole, onChange, unit }: { label: string; value: number; min: number; max: number; whole?: boolean; unit?: string; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const n = Number(text), bad = text.trim() === "" || !(n >= min && n <= max) || (!!whole && !Number.isInteger(n));
  const commit = () => { if (!bad && n !== value) onChange(n); };
  const latest = useRef(commit);
  latest.current = commit;
  useEffect(() => setText(String(value)), [value]);
  // Waits for a pause in typing, so that a half-typed number is neither drilled nor kept for Undo.
  useEffect(() => { const t = setTimeout(() => latest.current(), 600); return () => clearTimeout(t); }, [text]);
  return (
    <span className="num">
      <input aria-label={label} inputMode="decimal" value={text} aria-invalid={bad} title={bad ? `A ${whole ? "whole " : ""}number from ${min} to ${max}` : label}
        onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && commit()}
        onBlur={() => (bad ? setText(String(value)) : commit())} />{unit && <small>{unit}</small>}
    </span>
  );
}

export function JourneyFields({ journey, onChange }: { journey: Journey; onChange: (j: Journey) => void }) {
  const set = (p: Partial<Journey>) => onChange({ ...journey, ...p });
  return (
    <div className="journey">
      <label>Promise to the customer<NumField label="Promise in seconds" unit="s" min={0.1} max={600} value={journey.promise_ms / 1000} onChange={(n) => set({ promise_ms: Math.round(n * 1000) })} /></label>
      <label>Requests at peak<NumField label="Requests a second" unit="a second" min={0} max={1e6} value={journey.requests_per_s} onChange={(n) => set({ requests_per_s: n })} /></label>
      <label>Cost limit<NumField label="Cost limit in dollars" unit="$ a request" min={0} max={1e6} value={journey.cost_limit_usd} onChange={(n) => set({ cost_limit_usd: n })} /></label>
      <label>Evaluation floor for fallbacks<NumField label="Evaluation floor in percent" unit="%" min={0} max={100} value={journey.eval_floor_pct} onChange={(n) => set({ eval_floor_pct: n })} /></label>
    </div>
  );
}

interface Props {
  design: Design; frozen: string[]; without: Map<string, number | null | "unknown">;
  onCall: (service: string, to: string, change: Partial<Call>) => void; onFreeze: (team: string, on: boolean) => void;
}

export function Settings({ design, frozen, without, onCall, onFreeze }: Props) {
  const teams = ownReviews(design).filter((t) => t.calls.length);
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr><th>Team</th><th>Own review</th><th>Call</th><th>Timeout</th><th>Tries</th><th>Same request key</th><th>Fallback</th><th>Cannot change this quarter</th><th>Plan without this team</th></tr>
        </thead>
        {teams.map((t) => (
          <tbody key={t.team}>
            {t.calls.map(({ service, call }, i) => {
              const w = without.get(t.team), id = `${service.name} to ${call.to}`;
              return (
                <tr key={id}>
                  {i === 0 && <th scope="rowgroup" rowSpan={t.calls.length}>{t.team}</th>}
                  {i === 0 && <td rowSpan={t.calls.length}>{t.problems.length ? <span className="no">✕ {t.problems.join("; ")}</span> : <span className="yes">✓ Passes</span>}</td>}
                  <td className="call">{service.name}<br />to <b>{call.to}</b></td>
                  <td><NumField label={`${id}: timeout in ms`} unit="ms" min={1} max={600_000} value={call.timeout_ms} onChange={(n) => onCall(service.name, call.to, { timeout_ms: n })} /></td>
                  <td><NumField label={`${id}: tries`} whole min={1} max={6} value={call.attempts} onChange={(n) => onCall(service.name, call.to, { attempts: n })} /></td>
                  <td><input type="checkbox" aria-label={`${id}: same request key on every try`} checked={call.forwards_key} onChange={(e) => onCall(service.name, call.to, { forwards_key: e.target.checked })} /></td>
                  <td>{call.fallback
                    ? <label className="fall"><input type="checkbox" checked={call.fallback.live} onChange={(e) => onCall(service.name, call.to, { fallback: { ...call.fallback!, live: e.target.checked } })} /><span>{call.fallback.gives}<small>{call.fallback.live ? "live" : "agreed, not built"}{call.fallback.eval_pct !== undefined && `, evaluation ${call.fallback.eval_pct}%`}</small></span></label>
                    : <small>none agreed</small>}</td>
                  {i === 0 && <td rowSpan={t.calls.length}><input type="checkbox" aria-label={`${t.team} cannot change this quarter`} checked={frozen.includes(t.team)} onChange={(e) => onFreeze(t.team, e.target.checked)} /></td>}
                  {i === 0 && <td rowSpan={t.calls.length}>{frozen.includes(t.team) ? "Already left out" : w === undefined ? "Working" : w === null ? <span className="no">✕ No plan</span> : w === "unknown" ? "Too large to search" : `Effort ${w}`}</td>}
                </tr>
              );
            })}
          </tbody>
        ))}
      </table>
    </div>
  );
}
