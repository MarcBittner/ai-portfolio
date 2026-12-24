import { useEffect, useId, useState } from "react";
import { LIMITS } from "./store";
import type { ActionKind, Finding, Step, Verdict } from "./types";

export const num = (n: number) => (n < 0 ? "−" : "") + Math.abs(n).toLocaleString("en-US");
export const signed = (n: number) => (n > 0 ? "+" : "") + num(n);
export const hoursWord = (n: number) => `${num(n)} hour${Math.abs(n) === 1 ? "" : "s"}`;
export const claimLink = (task: string) => `#/claim/${encodeURIComponent(task)}`;

const VERDICTS: Record<Verdict, [string, string]> = {
  proven: ["✓", "Holds up"], unproven: ["–", "No proof"], costs: ["✕", "Costs time"], unjudged: ["?", "Cannot judge yet"],
};
export const VerdictChip = ({ verdict }: { verdict: Verdict }) => (
  <span className={`chip ${verdict}`}><b aria-hidden="true">{VERDICTS[verdict][0]}</b> {VERDICTS[verdict][1]}</span>
);

const people = (n: number) => (n === 1 ? "person" : "people");
export const ACTIONS: Record<ActionKind, (people: number) => string> = {
  spread: (n) => `Train ${n} ${people(n)} who ${n === 1 ? "has" : "have"} not started`,
  winback: (n) => `Hold a clinic for ${n} ${people(n)} who tried it but ${n === 1 ? "is" : "are"} not regular now`,
  stop: () => "Stop AI use for this work and tell the team why",
  rework: () => "Rework how the team uses AI here",
  measure: () => "Collect proof before anything else",
};

export function NumberField({ label, value, limit, onChange, unit }: {
  label: string; value: number; limit: keyof typeof LIMITS; onChange: (n: number) => void; unit?: string;
}) {
  const [text, setText] = useState(String(value));
  const id = useId();
  const [low, high] = LIMITS[limit];
  const ok = /^\d{1,8}$/.test(text.trim()) && +text >= low && +text <= high;
  useEffect(() => setText(String(value)), [value]);
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <span className="with-unit">
        <input id={id} inputMode="numeric" value={text} aria-invalid={!ok} aria-describedby={ok ? undefined : `${id}-e`}
          onChange={(e) => {
            const t = e.target.value;
            setText(t);
            if (/^\d{1,8}$/.test(t.trim()) && +t >= low && +t <= high) onChange(+t);
          }}
          onBlur={() => setText(String(value))} />
        {unit && <span>{unit}</span>}
      </span>
      {!ok && <small className="error" id={`${id}-e`}>Whole number from {num(low)} to {num(high)}. Still using {num(value)}.</small>}
    </div>
  );
}

/** Each bar starts where the one above ended, so the eye can follow the claim shrinking. */
export function Bridge({ steps, title }: { steps: Step[]; title: string }) {
  let running = 0;
  const bars = steps.map((s, i) => {
    const total = i === 0 || i === steps.length - 1;
    const from = total ? 0 : running;
    const to = total ? s.hours : running + s.hours;
    running = to;
    return { ...s, total, from, to };
  });
  const low = Math.min(0, ...bars.map((b) => b.to));
  const span = Math.max(1, ...bars.map((b) => b.to)) - low;
  const pct = (x: number) => (100 * (x - low)) / span;
  return (
    <ol className="bridge" aria-label={title}>
      {bars.map((b, i) => (
        <li key={b.label} className={b.total ? "total" : ""}>
          <span className="name">{b.label}</span>
          <span className="track" title={`${b.label}: ${hoursWord(b.hours)}`} aria-hidden="true">
            <i className={i === 0 ? "claimed" : i === bars.length - 1 ? "holds" : b.hours < 0 ? "cut" : "add"}
              style={{ left: `${pct(Math.min(b.from, b.to))}%`, width: `${Math.max(0.4, pct(Math.max(b.from, b.to)) - pct(Math.min(b.from, b.to)))}%` }} />
          </span>
          <span className="value">{b.total ? num(b.hours) : signed(b.hours)} h</span>
        </li>
      ))}
    </ol>
  );
}

export function Dots({ finding }: { finding: Finding }) {
  if (!finding.users || !finding.others) return null;
  const groups = [
    { name: "Regular users", cls: "holds", xs: finding.users.changes },
    { name: "Colleagues without AI", cls: "claimed", xs: finding.others.changes },
  ];
  const all = groups.flatMap((g) => g.xs);
  const reach = Math.max(1, ...all.map(Math.abs)) * 1.05;
  const low = Math.min(...all) < 0 ? -reach : -reach * 0.05;
  const pct = (x: number) => (100 * (x - low)) / (reach - low);
  const average = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;
  const say = (x: number) => `${Math.abs(x).toFixed(1)} minutes ${x >= 0 ? "faster" : "slower"}`;
  return (
    <figure className="dots">
      <figcaption>Minutes saved per finished item. One dot is one person. The line is the group’s average.</figcaption>
      {groups.map((g) => (
        <div key={g.name} className="dot-row">
          <span className="name">{g.name}<br /><small>average {say(average(g.xs))}</small></span>
          <span className="plot">
            <i className="zero" style={{ left: `${pct(0)}%` }} />
            {g.xs.map((x, i) => <i key={i} className={`dot ${g.cls}`} title={`One person: ${say(x)}`} style={{ left: `${pct(x)}%` }} />)}
            <i className="average" style={{ left: `${pct(average(g.xs))}%` }} />
          </span>
        </div>
      ))}
      <div className="dot-row axis" aria-hidden="true"><span className="name" /><span className="plot">
        <small style={{ left: `${pct(0)}%` }}>0</small><small className="end">faster →</small>
      </span></div>
    </figure>
  );
}

export function Trend({ finding }: { finding: Finding }) {
  const weeks = finding.trend.slice(-12);
  return (
    <figure className="trend">
      <figcaption>People at or above the bar, by week{finding.trend.length > 12 ? " (last 12 weeks)" : ""}</figcaption>
      <div className="columns">
        {weeks.map((w) => (
          <div key={w.week} className={w.week < finding.start ? "before" : ""} title={`Week ${w.week}: ${w.users} of ${w.people} people`}>
            <small>{w.users}</small>
            <i style={{ height: `${w.people ? (90 * w.users) / w.people : 0}px` }} />
            <small>{w.week}</small>
          </div>
        ))}
      </div>
      <small>Weeks. AI started here in week {finding.start}. Bar height is the share of people at work that week.</small>
    </figure>
  );
}
