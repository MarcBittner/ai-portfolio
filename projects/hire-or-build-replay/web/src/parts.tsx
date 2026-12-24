import { useState } from "react";
import type { Ask, Example, Part, Result, Stop } from "./types";
import { factLine, hours, num, percent, weekNames } from "./view";

export function Load({ result, ask }: { result: Result; ask: Ask }) {
  const { rows, hours: total, capacity, gap } = result.workload;
  const lane = rows.find((r) => r.kind === ask.kind);
  const scale = Math.max(total, capacity) * 1.02;
  return (
    <figure className="mt-5">
      <div className="relative pt-6">
        <div className="flex h-10 w-full gap-0.5" role="img" aria-label={`${hours(total)} of cases a week against ${hours(capacity)} of people`}>
          {rows.map((r, i) => (
            <div key={r.kind} title={`${r.kind}: ${hours(r.hours_a_week)} a week`} style={{ width: `${(r.hours_a_week / scale) * 100}%`, opacity: 1 - Math.min(i, 5) * 0.14 }} className="bg-pine" />
          ))}
        </div>
        <div className="absolute top-0 bottom-0 border-l-3 border-rust" style={{ left: `${Math.min(100, (capacity / scale) * 100)}%` }}>
          <span className="absolute top-0 right-2 text-sm font-semibold whitespace-nowrap text-rust">The team has {hours(capacity)}</span>
        </div>
      </div>
      <figcaption className="mt-2 text-soft">
        {hours(total)} of cases a week, {hours(capacity)} of people. {gap > 0 ? <b className="text-rust">{hours(gap)} short.</b> : <b className="text-pine">{hours(-gap)} spare.</b>}
        {lane && ` ${ask.kind}s take ${hours(lane.hours_a_week)}.`}
      </figcaption>
    </figure>
  );
}

export function WorkTable({ result, ask }: { result: Result; ask: Ask }) {
  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full text-sm tabular-nums sm:text-base max-sm:[&_td]:px-1.5 max-sm:[&_th]:px-1.5 max-sm:[&_th]:text-xs">
          <thead><tr><th>Kind of work</th><th>Cases a week</th><th>Minutes each</th><th>Hours a week</th><th>Share</th></tr></thead>
          <tbody>
            {result.workload.rows.map((r) => (
              <tr key={r.kind} className={r.kind === ask.kind ? "font-semibold text-pine" : ""}>
                <td>{r.kind}{r.kind === ask.kind && <span className="block text-sm font-normal text-soft">has a rule to replay</span>}</td>
                <td>{num(r.cases_a_week)}</td><td>{num(r.minutes_each)}</td><td>{num(r.hours_a_week)}</td><td>{percent(r.share)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details className="mt-2">
        <summary>Show the query behind this table</summary>
        <pre className="overflow-x-auto rounded-md bg-ink p-4 text-sm text-paper">{result.workload.sql}</pre>
      </details>
    </>
  );
}

export function Score({ part, weeks }: { part: Part; weeks: number[] }) {
  const facts: [string, string, boolean][] = [
    [String(part.acted), `acted on, of ${part.cases} cases in ${weekNames(weeks)}`, false],
    [String(part.different), "did something else than the person", part.different > 0],
    [String(part.handed_over), "handed to a person", false],
  ];
  if (part.worst_rate !== null) facts.push([part.acted ? percent(part.worst_rate) : "unknown", "how high the true rate of differences could be (95% sure)", false]);
  return (
    <dl className="my-4 grid grid-cols-2 gap-x-6 gap-y-4 lg:grid-cols-4">
      {facts.map(([value, label, bad]) => (
        <div key={label} className="flex flex-col-reverse justify-end">
          <dt className="text-sm text-soft">{label}</dt>
          <dd className={`text-3xl font-bold tabular-nums ${bad ? "text-rust" : ""}`}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function StopList({ stops, onToggle }: { stops: Stop[]; onToggle: (key: string) => void }) {
  return (
    <ul className="divide-y divide-line border-y border-line">
      {stops.map((s) => (
        <li key={s.key}>
          <label className="flex cursor-pointer gap-3 py-3">
            <input type="checkbox" checked={s.on} onChange={() => onToggle(s.key)} className="mt-1 size-5 shrink-0 accent-pine" />
            <span className="grid grow gap-x-6 sm:grid-cols-[1fr_15rem]">
              <span><b>{s.label}</b><span className="block text-sm text-soft">{s.why}</span></span>
              <span className="text-sm">{stopEffect(s)}</span>
            </span>
          </label>
        </li>
      ))}
    </ul>
  );
}

function stopEffect(s: Stop) {
  if (s.touches === 0) return <span className="text-soft">No such case in these weeks yet</span>;
  const good = s.touches - s.catches;
  return <>Catches <b className="text-rust">{s.catches}</b>{good > 0 ? <>, and gives up <b>{good}</b> the tool had right</> : ", gives up none"}</>;
}

export function Examples({ examples, total, ask, stops, onTurnOn }: { examples: Example[]; total: number; ask: Ask; stops: string[]; onTurnOn: (key: string) => void }) {
  if (examples.length === 0) return null;
  return (
    <div className="mt-5">
      <h3 className="font-bold">{examples.length === total ? "The cases it got different" : `${examples.length} of the ${total} cases it got different`}</h3>
      <div className="overflow-x-auto">
        <table className="w-full max-sm:block max-sm:[&_tbody]:block">
          <thead className="max-sm:hidden"><tr><th>Case</th><th>Tool</th><th>Person</th><th>What would catch it</th></tr></thead>
          <tbody>
            {examples.map((e) => (
              <tr key={e.id} className="max-sm:grid max-sm:grid-cols-2 max-sm:border-t max-sm:border-line max-sm:py-3 max-sm:[&>td]:border-0 max-sm:[&>td]:px-0 max-sm:[&>td]:py-1">
                <td className="max-w-md max-sm:col-span-2"><q>{e.message}</q><span className="block text-sm text-soft">Week {e.week}, {e.minutes} min. {factLine(e, ask.facts)}</span></td>
                <td className="font-semibold text-rust"><span className="sm:hidden">Tool: </span>{e.tool}<span className="block text-sm font-normal text-soft">{e.reason}</span></td>
                <td className="font-semibold"><span className="sm:hidden">Person: </span>{e.person}</td>
                <td className="text-sm max-sm:col-span-2"><span className="block text-soft sm:hidden">What would catch it</span>{e.caught_by && !stops.includes(e.caught_by)
                  ? <button className="min-h-11 cursor-pointer text-left font-semibold text-pine underline" onClick={() => onTurnOn(e.caught_by!)}>{e.caught_label}</button>
                  : "None of the stops. Ask the person why."}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

const TONE = { no_gap: "bg-pine-pale", build: "bg-pine text-white", bridge: "bg-gold-pale", not_yet: "bg-gold-pale", hire: "bg-rust-pale", hire_and_build: "bg-rust-pale" };

export function Decision({ result, replayed, ask }: { result: Result; replayed: boolean; ask: Ask }) {
  const v = result.verdict;
  const open = !replayed && v.kind !== "no_gap";
  return (
    <section aria-live="polite" aria-label="Decision" className={`rounded-lg p-5 ${open ? "bg-gold-pale" : TONE[v.kind]}`}>
      <p className="text-sm font-semibold opacity-80">Decision</p>
      <p className="mt-1 text-xl leading-snug font-bold">{open ? "Open. Would a tool cover the missing hours?" : `${v.headline}.`}</p>
      <ul className="mt-3 space-y-2">
        {open ? <li>Replay the {ask.tool_name} on cases the team already closed. The answer comes from what people really did.</li>
          : v.reasons.map((r) => <li key={r}>{r}</li>)}
      </ul>
      {!open && v.mode && (
        <dl className="mt-4 grid grid-cols-3 gap-3 border-t border-current/25 pt-3 text-sm">
          <Fact label="given back a week" value={hours(v.saved)} />
          <Fact label={v.gap_after > 0 ? "still short" : "spare"} value={hours(Math.abs(v.gap_after))} />
          <Fact label="a hire would add" value={hours(v.hire_adds)} />
        </dl>
      )}
    </section>
  );
}

const Fact = ({ label, value }: { label: string; value: string }) => (
  <div className="flex flex-col-reverse justify-end"><dt className="opacity-80">{label}</dt><dd className="text-lg font-bold tabular-nums">{value}</dd></div>
);

export function Copy({ text, children }: { text: () => string; children: string }) {
  const [state, setState] = useState(children);
  return (
    <button className="btn-quiet" onClick={async () => {
      try { await navigator.clipboard.writeText(text()); setState("Copied"); } catch { setState("Copy is blocked here"); }
      setTimeout(() => setState(children), 2000);
    }}>{state}</button>
  );
}
