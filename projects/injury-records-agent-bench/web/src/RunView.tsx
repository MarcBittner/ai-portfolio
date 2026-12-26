import type { Run } from "./api.ts";
import { count, ENDING, money } from "./words.ts";

export function RunView({ title, step, runs }: { title: string; step: string; runs: { in_use: Run; test: Run } }) {
  return (
    <>
      <h2>{title}</h2>
      <p className="hint">At the step "{step}"</p>
      <div className="two">
        <One name="Version in use" run={runs.in_use} />
        <One name="Version to test" run={runs.test} />
      </div>
    </>
  );
}

function One({ name, run }: { name: string; run: Run }) {
  return (
    <article>
      <h3>{name} <span className={`tag ${run.ending}`}>ends {ENDING[run.ending]}</span></h3>
      {run.problems.length ? <ul className="problems">{run.problems.map((p) => <li key={p}>{p}</li>)}</ul>
        : <p>{run.letter ? `One letter over ${money(run.letter.total)}, approved and sent. Bills since the accident: ${money(run.right_total)}.` : "Nothing went out after the change, and a person has the case."}</p>}
      <ol className="lines">
        {run.lines.map((l, i) => (
          <li key={i} className={`${l.bad ? "bad" : ""} ${l.seen ? "" : "unseen"}`}>
            <span className="day">Day {l.day}</span>
            <span>{l.text}{!l.seen && <small> {l.who === "system" ? "The agent only sees that no answer came." : "The agent is not told."}</small>}</span>
          </li>
        ))}
      </ol>
      <p className="hint">{count(run.days, "day")}, {count(run.calls, "tool call")}, {count(run.person_minutes, "minute")} of a person</p>
    </article>
  );
}
