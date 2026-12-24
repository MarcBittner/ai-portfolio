import { useState } from "react";
import { show } from "./calendar";
import { countBack, type Plan, settledRoute } from "./engine";
import { blockedReason, CALL_NAME, money, optionNote, percent, reason, runnerUp } from "./explain";
import { NumberField } from "./fields";
import { judgeTally, MIN_RUNS, parseRuns, countInside, recordResult, waitsFor } from "./results";
import { sampleLog } from "./sample";
import { CALLS, type Part, type Project, type Route, type Unknown } from "./types";

interface Props {
  project: Project;
  plan: Plan;
  part: Part;
  onEdit: (label: string, next: Project, jump?: boolean) => void;
  /** The part whose sample log is to be filled in, and how often that was asked for. */
  preset: { part: string; count: number };
}

const days = (r: Route) => [r.lead && `${r.lead} days to get the parts`, r.work && `${r.work} working days`].filter(Boolean).join(", ") || "no time";

export function Detail({ project, plan, part, preset, onEdit }: Props) {
  const u = part.unknown!;
  const steps = countBack(project, part.name);
  const call = plan.calls.get(part.name);
  const replace = (label: string, next: Part) =>
    onEdit(label, { ...project, parts: project.parts.map((x) => (x.name === part.name ? next : x)) });
  return (
    <section className="panel detail" aria-labelledby="detail-title">
      <p className="over">{[part.exhibit, part.name].filter(Boolean).join(", ")}</p>
      <h2 id="detail-title">{u.question}</h2>
      {call ? (
        <p className="verdict">
          <b>{CALL_NAME[call]}.</b> {reason(project, plan, part.name)} <Next plan={plan} name={part.name} />
        </p>
      ) : (
        <p className="verdict">
          <b>{part.settled === "works" ? "Proven." : "The idea failed its test."}</b> {part.lastResult}. Now building “{settledRoute(part).label}”, which has to start by {show(plan.last.get(part.name)!.drawn)}.
        </p>
      )}

      <h3>Why {show(plan.last.get(part.name)!.bothOpen)} is the last day</h3>
      <ol className="chain">
        {steps.map((s) => (
          <li key={s.part}>
            <time>{show(s.start)}</time>
            <span><b>{s.part}</b> {s.route.label}: {days(s.route)}</span>
          </li>
        ))}
        <li className="open"><time>{show(project.opening)}</time><span><b>Doors open</b></span></li>
      </ol>

      {call && (
        <>
          <h3>What each call costs the whole project</h3>
          <small>Expected spend, plus what the ideas you may lose are worth.</small>
          <ul className="options">
            {CALLS.map((c) => {
              const option = plan.options.get(part.name)![c];
              const extra = option.total - plan.total;
              const possible = option.total < Infinity;
              return (
                <li key={c} className={c === call ? "on" : ""}>
                  <div>
                    <b>{CALL_NAME[c]}</b>
                    <span className="price">{!possible ? "not possible" : c === call ? money(option.total) : `${extra < 0 ? "−" : "+"}${money(Math.abs(extra))}`}</span>
                  </div>
                  <p>{optionNote(project, plan, part.name, c)}</p>
                  {c === call ? (
                    part.lock && <button onClick={() => replace(`${part.name}: back to the plan’s call`, { ...part, lock: undefined })}>Let the plan decide</button>
                  ) : (
                    <button disabled={!possible} onClick={() => replace(`${part.name}: your call, ${CALL_NAME[c]}`, { ...part, lock: c })}>Choose “{CALL_NAME[c]}”</button>
                  )}
                </li>
              );
            })}
          </ul>
          <Bench key={`${part.name} ${part.tally?.total ?? 0} ${preset.count}`} project={project} plan={plan} part={part} preset={preset} onEdit={onEdit} />
        </>
      )}
    </section>
  );
}

export function Numbers({ project, part, onEdit }: Omit<Props, "plan" | "preset">) {
  const u = part.unknown!;
  const replace = (label: string, next: Part) =>
    onEdit(label, { ...project, parts: project.parts.map((x) => (x.name === part.name ? next : x)) });
  const setUnknown = (label: string, patch: Partial<Unknown>) => replace(`${part.name}: ${label}`, { ...part, unknown: { ...u, ...patch } });
  const setFallback = (label: string, patch: Partial<Route>) => setUnknown(label, { fallback: { ...u.fallback, ...patch } });
  const setDrawn = (label: string, patch: Partial<Route>) => replace(`${part.name}: ${label}`, { ...part, drawn: { ...part.drawn, ...patch } });

  return (
    <section className="panel numbers" aria-labelledby="numbers-title">
      <h2 id="numbers-title">Numbers behind {part.name}</h2>
      <div className="routes">
        <fieldset>
          <legend>As drawn: {part.drawn.label}</legend>
          <NumberField label="Chance it works, %" value={u.odds} max={100} onChange={(v) => setUnknown(`chance ${v}%`, { odds: v })} />
          <NumberField label="Lead days" value={part.drawn.lead} max={365} onChange={(v) => setDrawn(`lead time ${v} days`, { lead: v })} />
          <NumberField label="Work days" value={part.drawn.work} max={200} onChange={(v) => setDrawn(`${v} work days`, { work: v })} />
          <NumberField label="Cost, $" value={part.drawn.cost} max={1e8} whole={false} onChange={(v) => setDrawn(`cost ${money(v)}`, { cost: v })} />
          <NumberField label="Idea is worth, $" value={u.ideaValue} max={1e8} whole={false} onChange={(v) => setUnknown(`idea worth ${money(v)}`, { ideaValue: v })} />
        </fieldset>
        <fieldset>
          <legend>Fallback: {u.fallback.label}</legend>
          <NumberField label="Fallback lead days" value={u.fallback.lead} max={365} onChange={(v) => setFallback(`fallback lead time ${v} days`, { lead: v })} />
          <NumberField label="Fallback work days" value={u.fallback.work} max={200} onChange={(v) => setFallback(`fallback ${v} work days`, { work: v })} />
          <NumberField label="Fallback cost, $" value={u.fallback.cost} max={1e8} whole={false} onChange={(v) => setFallback(`fallback cost ${money(v)}`, { cost: v })} />
        </fieldset>
        <fieldset className="wide">
          <legend>The test</legend>
          <NumberField label="Test days" value={u.testDays} min={1} max={90} onChange={(v) => setUnknown(`${v} test days`, { testDays: v })} />
          <NumberField label="Test parts, $" value={u.testCost} max={1e8} whole={false} onChange={(v) => setUnknown(`test parts ${money(v)}`, { testCost: v })} />
        </fieldset>
      </div>
    </section>
  );
}

function Next({ plan, name }: { plan: Plan; name: string }) {
  const { call, extra } = runnerUp(plan, name);
  if (extra === Infinity) return null;
  return extra < 0 ? <>“{CALL_NAME[call]}” would cost {money(-extra)} less.</> : <>The next best call, “{CALL_NAME[call]}”, costs {money(extra)} more.</>;
}

function Bench({ project, plan, part, preset, onEdit }: Props) {
  const u = part.unknown!;
  const [log, setLog] = useState(() => (preset.part === part.name && sampleLog(part)) || "");
  const [errors, setErrors] = useState<string[]>([]);
  const first = waitsFor(plan, part.name);
  const sample = sampleLog(part);
  const { runs, errors: found } = parseRuns(log);
  const ready = log.trim() && !found.length;
  const inside = countInside(runs, u.pass) + (part.tally?.inside ?? 0);
  const total = runs.length + (part.tally?.total ?? 0);
  const verdict = ready ? judgeTally(inside, total, u.pass) : null;
  const slot = plan.tests.find((t) => t.part === part.name);

  const record = () => {
    if (found.length) return setErrors(found);
    setErrors([]);
    onEdit(`${part.name}: test result recorded`, recordResult(project, part.name, runs, plan), true);
  };

  return (
    <>
      <h3 id="bench">Record the bench test</h3>
      <p>
        Passes when {u.pass.share}% of runs are {u.pass.atMost ? "at most" : "at least"} {`${u.pass.limit} ${u.pass.unit}`.trim()}, with at most a 10% chance that luck did it. No log under {MIN_RUNS} runs can fail it.
        {part.tally && ` So far ${part.tally.inside} of ${part.tally.total} runs were inside; a new log is added to them.`}
      </p>
      <label htmlFor="log">Bench log, one run per line. The last column is the reading; write “lost” for a run without one.</label>
      <textarea id="log" rows={5} spellCheck={false} value={log} onChange={(e) => { setLog(e.target.value); setErrors([]); }} placeholder={"run,reading\n1,84\n2,lost"} />
      {verdict && (
        <p className={`reading v-${verdict.verdict}`} role="status">
          {inside} of {total} runs inside ({percent(inside / total)}).{" "}
          {verdict.verdict === "works" ? "Enough to call it proven." : verdict.verdict === "fails" ? "Too many misses: the idea fails." : `Not settled: ${verdict.needed.toLocaleString("en-US")} more clean ${verdict.needed === 1 ? "run" : "runs"} would pass it.`}
        </p>
      )}
      {errors.length > 0 && (
        <div className="error" role="alert">{errors.slice(0, 4).map((e) => <div key={e}>{e}</div>)}{errors.length > 4 && <div>And {errors.length - 4} more lines.</div>}</div>
      )}
      <div className="row">
        {sample && <button onClick={() => { setLog(sample); setErrors([]); }}>Load a sample log</button>}
        <button className="main" disabled={!!first} onClick={record}>Record result</button>
      </div>
      {first ? (
        <small>{slot!.person} tests {first} first. Record that result before this one.</small>
      ) : (
        !slot && <small>{blockedReason(project, plan, part.name) ?? "No bench days are booked for this part."} A result you already have can still be recorded; it counts from the planning day and costs nothing.</small>
      )}
    </>
  );
}
