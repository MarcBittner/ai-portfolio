import { useEffect, useState } from "react";
import { at, clock, day, days, duration, editNode, iso, nights, runTime, ticks, when } from "./lib";
import type { Inputs, Manifest, Plan, Step } from "./types";

const ACTION: Record<Step["action"], string> = {
  replace_days: "Replace days", replace_all: "Replace all days", rebuild: "Rebuild", correct: "Write a correction", by_hand: "By hand",
};
const LIMIT = 40;

function dates(s: Step): string {
  if (!s.day_from || !s.day_to) return s.action === "by_hand" ? "not possible" : "whole table";
  if (s.bucket === "day") return `${days(s.day_from, s.day_to)}`;
  return `${s.bucket}s from ${day(s.day_from)}`;
}

function staysWrong(s: Step): string {
  if (!s.still_wrong) return "";
  if (s.still_wrong === "all") return "every day that holds bad rows";
  return s.bucket && s.bucket !== "day" ? `${s.bucket} from ${days(...s.still_wrong)}` : days(...s.still_wrong);
}

export default function Run({ plan, inputs, manifest, setManifest }: { plan: Plan; inputs: Inputs; manifest: Manifest; setManifest: (m: Manifest) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  const jobs = plan.steps.filter((s) => s.start);
  const deadlines = Object.values(manifest.exposures)
    .map((e) => ({ label: (e.label ?? e.name) as string, due: e.config?.meta?.due as string | undefined, reads: e.depends_on.nodes as string[] }))
    .filter((e): e is { label: string; due: string; reads: string[] } => Boolean(e.due));
  const from = at(inputs.start);
  const last = jobs.reduce((t, s) => Math.max(t, at(s.end!)), from + 3_600_000);
  const near = deadlines.map((d) => at(d.due)).filter((t) => t > from && t < last + 18 * 3_600_000);
  const to = Math.max(last, ...near) + (last - from) * 0.02;
  const x = (t: number) => `${((t - from) / (to - from)) * 100}%`;
  const bands = nights(from, to, inputs.night_from, inputs.night_to);
  const marks = ticks(from, to);
  const shown = all ? plan.steps : plan.steps.slice(0, LIMIT);

  return <section>
    <h2>What runs, in this order</h2>
    <p className="sub">Earliest deadline first, never during the nightly load. Select a table to see why, to read its SQL or to change it.</p>
    <div className="scroll"><div className="gantt">
      <div className="line axis"><span>Table</span><span>What is replaced</span>
        <div className="track">{marks.map((t) => <span key={t} className="tick" style={{ left: x(t) }}>
          {clock(iso(t)) === "00:00" ? day(iso(t).slice(0, 10)) : clock(iso(t))}</span>)}</div></div>
      {shown.map((s, i) => {
        const due = deadlines.filter((d) => d.reads.includes(s.id) && at(d.due) > from && at(d.due) <= to);
        return <div key={s.id}>
          <button className={`line job ${open === s.id ? "open" : ""}`} aria-expanded={open === s.id} onClick={() => setOpen(open === s.id ? null : s.id)}>
            <span className="mono">{i + 1}. {s.model}</span>
            <span>{ACTION[s.action]}<small>{dates(s)}</small>{s.still_wrong && <small className="lost">stays wrong: {staysWrong(s)}</small>}</span>
            <span className="track">
              {marks.map((t) => <i key={t} className="grid" style={{ left: x(t) }} />)}
              {bands.map(([a, b]) => <i key={a} className="night" style={{ left: x(a), width: `calc(${x(b)} - ${x(a)})` }} />)}
              {s.parts.length || !s.start ? null : <Bar s={s} a={s.start} b={s.end!} x={x} />}
              {s.parts.map((p) => <Bar key={p.start} s={s} a={p.start} b={p.end} x={x} span={days(p.from, p.to)} />)}
              {due.map((d) => <i key={d.label} className={`due ${s.end && at(s.end) > at(d.due) ? "missed" : ""}`} style={{ left: x(at(d.due)) }}
                title={`${d.label}: needed by ${when(d.due)}`} />)}
              {!s.start && <em>cannot be rerun</em>}
            </span>
          </button>
          {open === s.id && <Detail key={s.sql.join()} s={s} plan={plan} inputs={inputs} manifest={manifest} setManifest={setManifest} />}
        </div>;
      })}
    </div></div>
    {plan.steps.length > LIMIT && <button className="small" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${plan.steps.length} tables`}</button>}
    <p className="legend"><span><i className="key bar" />job</span><span><i className="key night" />nightly load</span>
      <span><i className="key due" />needed by</span><span><i className="key due missed" />needed by, missed</span></p>
    {plan.untouched.length > 0 && <p className="note"><b>Left alone:</b> {plan.untouched.slice(0, 12).map((u) => u.model).join(", ")}
      {plan.untouched.length > 12 && ` and ${plan.untouched.length - 12} more`}. {plan.untouched.length === 1 ? "It sits" : "They sit"} downstream of the same source, but
      {plan.untouched.length === 1 ? " its" : " their"} SQL never reads {inputs.column === "*" ? "the bad rows" : inputs.column}.</p>}
  </section>;
}

function Bar({ s, a, b, x, span }: { s: Step; a: string; b: string; x: (t: number) => string; span?: string }) {
  return <i className={`bar ${s.action}`} style={{ left: x(at(a)), width: `max(3px, calc(${x(at(b))} - ${x(at(a))} - 2px))` }}
    title={`${s.model}${span ? `, ${span}` : ""}: ${when(a)} to ${clock(b)}`} />;
}

function Detail({ s, plan, inputs, manifest, setManifest }: { s: Step; plan: Plan; inputs: Inputs; manifest: Manifest; setManifest: (m: Manifest) => void }) {
  const node = manifest.nodes[s.id];
  const meta = node.config?.meta ?? {};
  const [sql, setSql] = useState<string>((node.compiled_code ?? "").trim());
  const [dayColumn, setDayColumn] = useState<string>(meta.partition_by ?? node.config?.event_time ?? "");
  const [released, setReleased] = useState<boolean>(Boolean(meta.released));
  useEffect(() => { setSql((node.compiled_code ?? "").trim()); setReleased(Boolean(meta.released)); }, [node]);
  const changed = sql !== (node.compiled_code ?? "").trim() || released !== Boolean(meta.released) || dayColumn !== (meta.partition_by ?? node.config?.event_time ?? "");
  return <div className="detail">
    <div>
      <h3>Why</h3>
      <ul>{s.why.map((w) => <li key={w}>{w}</li>)}</ul>
      <p>Reads {s.reads.join(", ")}. Loads as <b>{s.loads}</b>.{s.start && <> Runs {duration(s.minutes)}{s.parts.length > 1 && `, in ${s.parts.length} parts around the nightly load`}.</>}</p>
      {s.start && <p className="soft">{runTime(s, plan.advice.size, plan.advice.size_name, inputs.speedup)}
        {s.timed ? " The minutes come from the project." : " The project gives no run time, so 1 minute and 1 minute per day are assumed."}</p>}
      {s.still_wrong && <p className="lost">✕ Stays wrong: {staysWrong(s)}.</p>}
      {s.sql.length > 0 && <details><summary>SQL that will run</summary><pre>{s.sql.map((q) => `${q};`).join("\n")}</pre></details>}
    </div>
    <form onSubmit={(e) => { e.preventDefault(); setManifest(editNode(manifest, s.id, { sql, meta: { released, partition_by: dayColumn.trim() || null } })); }}>
      <h3>Change this model</h3>
      <label>Compiled SQL<textarea spellCheck={false} rows={Math.min(16, sql.split("\n").length + 1)} value={sql} onChange={(e) => setSql(e.target.value)} /></label>
      <div className="row">
        <label>Date column<input value={dayColumn} onChange={(e) => setDayColumn(e.target.value)} /></label>
        <label className="check"><input type="checkbox" checked={released} onChange={(e) => setReleased(e.target.checked)} />Already sent outside</label>
        <button disabled={!changed}>Plan with this change</button>
      </div>
    </form>
  </div>;
}
