import { useState } from "react";
import type { Scenario, Trigger } from "./engine/samples";
import { TRIGGERS } from "./engine/verdict";
import type { Run } from "./engine/workflow";

const SHOWN = 40;
const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const day = (d: string) => `${Number(d.slice(8))} ${MONTHS[Number(d.slice(5, 7)) - 1]}`;

export function WorkflowSection({ run, trigger, setTrigger, scenario, back }: { run: Run | null; trigger: Trigger; setTrigger: (t: Trigger) => void; scenario: Scenario; back: () => void }) {
  const [log, setLog] = useState(false);
  const did = run?.calls.filter((c) => c.kind === "do").length ?? 0;
  const undid = (run?.calls.length ?? 0) - did;
  const stuck = new Map(run?.stuck.map((s) => [s.id, s]));
  return (
    <section id="workflow" tabIndex={-1}>
      <h2>4. The workflow, run for 30 days</h2>
      <p>The query runs once a day on the dated changes in the tables: a course finished, a leave ended, somebody gone. The step is <b>{scenario.action}</b>.</p>
      <fieldset>
        <legend>When should it act?</legend>
        {TRIGGERS.map((t) => (
          <label key={t.id}><input type="radio" name="trigger" checked={trigger === t.id} onChange={() => setTrigger(t.id)} /> {t.label}</label>
        ))}
      </fieldset>
      {!run ? <p className="warn">Repair the query first.</p> : <>
        <p className={run.needless || run.stuck.length ? "bad" : "good"}>
          {did} x {scenario.action}{undid ? `, ${undid} x ${scenario.undo}` : ""}. {run.needless ? `${run.needless} of these calls change nothing.` : "No call is wasted."}{" "}
          {run.stuck.length ? run.stuck.slice(0, 3).map((s) => `${run.tracks.find((t) => t.id === s.id)!.name}: off the list since ${s.from}, ${scenario.stuck} for ${s.days} ${s.days === 1 ? "day" : "days"}.`).join(" ") : "Nobody is left in the wrong state."}
        </p>
        {run.tracks.length === 0 ? <p>Nobody is on the list in these 30 days.</p> : <>
          <div className="scroll">
            <table className="grid">
              <thead><tr><th>Person</th>{run.dates.map((d, i) => <th key={d}>{i % 5 === 0 ? day(d) : ""}</th>)}</tr></thead>
              <tbody>
                {run.tracks.slice(0, SHOWN).map((t) => (
                  <tr key={t.id}>
                    <th scope="row">{t.name}{stuck.has(t.id) && <em> stuck</em>}</th>
                    {t.days.map((x, i) => {
                      const undone = !x.on && x.calls > 0;
                      const wasted = run.calls.some((c) => c.id === t.id && c.date === run.dates[i] && c.needless);
                      const what = [x.listed ? "on the list" : "off the list", x.on ? "action in force" : "", x.calls ? `${x.calls} ${x.calls === 1 ? "call" : "calls"}` : ""].filter(Boolean).join(", ");
                      return <td key={i} title={`${run.dates[i]}: ${what}`} className={`${x.listed ? "in" : ""} ${x.on && !x.listed ? "stuck" : ""}`}>{x.calls ? <i className={wasted ? "waste" : undone ? "undo" : "do"}>{undone ? "↩" : x.calls > 1 ? x.calls : "●"}</i> : ""}</td>;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {run.tracks.length > SHOWN && <p>The first {SHOWN} of {run.tracks.length} people.</p>}
          <p className="legend"><span className="key in" /> on the list <span className="key stuck" /> off the list, action still in force <i className="do">●</i> call <i className="waste">●</i> call that changes nothing <i className="undo">↩</i> undone</p>
          <button onClick={() => setLog(!log)}>{log ? "Hide the calls" : `Show the ${run.calls.length} calls`}</button> <button onClick={back}>Back to the verdict</button>
          {log && <div className="scroll"><table>
            <thead><tr><th>Day</th><th>Person</th><th>Step</th><th>Why</th></tr></thead>
            <tbody>{run.calls.slice(0, 200).map((c, i) => <tr key={i} className={c.needless ? "wrong" : ""}><td>{c.date}</td><td>{c.name}</td><td>{c.kind === "do" ? scenario.action : scenario.undo}</td><td>{c.reason}{c.needless ? ", changes nothing" : ""}</td></tr>)}</tbody>
          </table>{run.calls.length > 200 && <p>The first 200 calls.</p>}</div>}
        </>}
      </>}
    </section>
  );
}
