import type { CSSProperties } from "react";
import { dayBy, mondayOf, short } from "./model/calendar";
import type { Plan, Run, Step, Work } from "./model/types";
import { days, sayStatus } from "./model/words";

const LOOK: Record<Step, string> = {
  write: "write", review: "review", "wait-owner": "wait", "wait-approver": "wait", "wait-work": "wait",
  frozen: "frozen", "wait-release": "release", import: "import",
};
const SAY: Record<string, string> = {
  write: "Writing", review: "Approval by a second person", wait: "Waiting for a person or other work", frozen: "Error budget used up",
  release: "In the cloud, waiting for the release", import: "Customer imports it",
};

function bars(steps: Step[]) {
  const out: { look: string; from: number; to: number }[] = [];
  steps.forEach((s, d) => {
    const look = LOOK[s];
    const last = out.at(-1);
    if (last?.look === look) last.to = d + 1;
    else out.push({ look, from: d, to: d + 1 });
  });
  return out;
}

export function Board({ plan, run, rows, shown, onPick }: {
  plan: Plan; run: Run; rows: string[]; shown: string | null; onPick: (id: string) => void;
}) {
  const work = new Map([...plan.work, ...plan.stopped].map((w) => [w.id, w]));
  const promised = rows.filter((id) => work.get(id)?.due);
  const rest = rows.filter((id) => !work.get(id)?.due);
  const ends = promised.flatMap((id) => {
    const f = run.fates.get(id);
    return [f?.arrives ?? 0, dayBy(run.days, work.get(id)!.due)];
  });
  const span = Math.min(run.days.length, Math.max(20, ...ends.map((e) => e + 2)));
  const at = (d: number) => `${(100 * d) / span}%`;
  const weeks: { iso: string; d: number }[] = [];
  run.days.slice(0, span).forEach((iso, d) => {
    if (d > 0 && mondayOf(iso) === mondayOf(run.days[d - 1])) return;
    // A week cut short by a holiday leaves no room for its label on a long timeline.
    if (d === 0 || span <= 30 || d - weeks.at(-1)!.d >= 5) weeks.push({ iso, d });
  });
  const cuts = plan.rules.cuts.map((c) => ({ c, d: dayBy(run.days, c) })).filter((x) => x.d >= 0 && x.d < span);

  const row = (id: string) => {
    const w: Work = work.get(id)!;
    const f = run.fates.get(id);
    const due = w.due ? dayBy(run.days, w.due) : null;
    return (
      <button key={id} className={`row ${shown === id ? "on" : ""}`} onClick={() => f && onPick(id)} disabled={!f} aria-pressed={shown === id}>
        <span className="who">
          {w.due ? (
            <>
              <b>{w.customer}</b>
              <span>{w.id}: {w.title}</span>
              <span>{w.delivery}, promised {short(w.due)}{w.fixed && <em>cannot move</em>}</span>
            </>
          ) : <span>{w.id}: {w.title}</span>}
        </span>
        <span className="track" style={{ "--cols": span } as CSSProperties}>
          {cuts.map((x) => <i key={x.c} className="cut" style={{ left: at(x.d + 1) }} />)}
          {f && bars(f.steps.slice(0, span)).map((b) => (
            <i key={b.from} className={`bar ${b.look}`} style={{ left: at(b.from), width: at(b.to - b.from) }}
              title={`${SAY[b.look]}: ${days(b.to - b.from)}, from ${short(run.days[b.from])}`} />
          ))}
          {f && f.lastMerge !== null && f.lastMerge >= 0 && w.delivery !== "cloud" && f.lastMerge < span && (
            <i className="limit" style={{ left: at(f.lastMerge + 1) }} title={`Last day it can merge: ${short(run.days[f.lastMerge])}`} />
          )}
          {due !== null && due >= 0 && due < span && <i className="due" style={{ left: at(due + 1) }} title={`Promised for ${short(w.due)}`} />}
        </span>
        <span className={`fate ${f?.missed || (f && f.arrives === null) || (!f && w.due) ? "late" : ""}`}>
          {!f ? "Stopped" : w.due ? <>{f.missed ? "✕ " : "✓ "}{sayStatus(run, w)}</> : f.arrives === null ? "✕ Never merges" : short(run.days[f.arrives])}
        </span>
      </button>
    );
  };

  return (
    <section className="board">
      <div className="legend">
        {["write", "review", "wait", "frozen", "release", "import"].map((k) => <span key={k}><i className={`bar ${k}`} />{SAY[k]}</span>)}
        <span><i className="limit" />Last day it can merge</span>
        <span><i className="due" />Promised date</span>
      </div>
      <div className="scroll">
        <div className="grid">
          <div className="row head">
            <span>Promise</span>
            <span className="track axis">
              {weeks.filter((x) => x.d <= span - 3).map((x) => <span key={x.iso} style={{ left: at(x.d) }}>{short(x.iso)}</span>)}
              {cuts.map((x) => <b key={x.c} style={{ left: at(x.d + 1) }}>release</b>)}
            </span>
            <span>Reaches the customer</span>
          </div>
          {promised.map(row)}
          {rest.length > 0 && <div className="row head"><span>Not promised to anyone</span></div>}
          {rest.map(row)}
        </div>
      </div>
      <p className="hint">Each step is one working day. Press a row to see what it waits for.</p>
    </section>
  );
}
