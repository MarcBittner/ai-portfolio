import { useState } from "react";
import type { Case, TestRun } from "./types.ts";

const said: Record<Case["verdict"], string> = {
  caught: "Caught", missed: "Missed", "wrong line": "Flagged the wrong line", clean: "Left alone, rightly", "false alarm": "False alarm",
};
const good = (c: Case) => c.verdict === "caught" || c.verdict === "clean";

function Code({ c }: { c: Case }) {
  return (
    <div className="scroll">
      <pre>{c.code.split("\n").map((line, i) => (
        <span key={i} className={c.lines.includes(i + 1) ? "planted" : c.line === i + 1 ? "named" : undefined}><i>{i + 1}</i>{line || " "}{"\n"}</span>
      ))}</pre>
    </div>
  );
}

export function TestPanel({ run }: { run: TestRun }) {
  const areas = Object.keys(run.areas);
  const [area, setArea] = useState(areas[0]);
  const bugs = run.cases.filter((c) => c.lines.length);
  const caught = bugs.filter((c) => c.verdict === "caught").length;
  const alarms = run.cases.filter((c) => c.verdict === "false alarm").length;
  const shown = run.cases.filter((c) => c.area === area);
  return (
    <section id="test" className="panel">
      <h2>Known-bug test: caught {caught} of {bugs.length}</h2>
      <p className="text">
        Each area has 6 small changes with a planted bug and 2 clean ones. A catch counts only when the agent names the planted line.
        It raised {alarms} false {alarms === 1 ? "alarm" : "alarms"} on {run.cases.length - bugs.length} clean changes.
      </p>
      <p className={`source ${run.by}`}><b>{run.by === "model" ? "Reviewed by a language model" : "Reviewed by fixed rules"}</b> {run.why} Run at {run.at}.</p>
      <div className="tabs" role="group" aria-label="Area">
        {areas.map((x) => (
          <button key={x} aria-pressed={x === area} onClick={() => setArea(x)}>{x} <b>{run.areas[x].caught}/{run.areas[x].caught + run.areas[x].missed}</b></button>
        ))}
      </div>
      <ul className="cases">
        {shown.map((c) => (
          <li key={c.id} className={good(c) ? "ok" : "over"}>
            <h3>{c.title} <span>{said[c.verdict]}</span></h3>
            {c.lines.length > 0 && <p><b>Planted:</b> {c.planted}</p>}
            {c.line > 0 && <p><b>{run.by === "model" ? "The agent" : "The rules"} said, line {c.line}:</b> {c.said || "no reason given"}</p>}
            <Code c={c} />
          </li>
        ))}
      </ul>
    </section>
  );
}
