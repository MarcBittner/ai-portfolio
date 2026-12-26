import { useState } from "react";
import type { CheckKey, Result, Settings } from "./api.ts";
import { euro } from "./words.ts";

export function Evidence({ show, r, settings, own }: { show: CheckKey; r: Result; settings: Settings; own: boolean }) {
  const e = r.evidence;
  const [at, setAt] = useState(0);
  if (show === "dropped") {
    const by = Object.entries(e.dropped.by);
    if (!by.length) return <p>Every run in this log came back with an answer. Nothing changes.</p>;
    return <>
      <p>{by.map(([n, k]) => `${n}: ${k} ${k === 1 ? "run" : "runs"}`).join(". ")}. Without an answer, a person has to do the case. So each one now counts as wrong.</p>
      {e.dropped.examples.length > 0 && <div className="scroll"><table>
        <thead><tr><th>Case</th><th>Run</th><th>Seconds</th><th>What the trace says</th></tr></thead>
        <tbody>{e.dropped.examples.slice(0, 4).map((x) => <tr key={x.approach + x.case + x.run}>
          <td>{x.case}</td><td>{x.run}</td><td>{x.seconds ?? "–"}</td><td><Trace text={x.trace} /></td></tr>)}</tbody>
      </table></div>}
    </>;
  }
  if (show === "copies") {
    if (!e.texts) return <p>No case list was given, so this check could not look for copies. Paste one under "Use your own run log".</p>;
    if (!e.copies.length) return <p>No test case is a near copy of a tuning example. Nothing changes.</p>;
    const c = e.copies[Math.min(at, e.copies.length - 1)];
    return <>
      <p>{e.copies.length} test {e.copies.length === 1 ? "case is" : "cases are"} nearly the same text as an example used while building. That tests memory, not skill. They no longer count.</p>
      <div className="pair">
        <blockquote><b>Test case {c.case}</b>{c.text}</blockquote>
        <blockquote><b>Tuning example {c.of}</b>{c.of_text}</blockquote>
      </div>
      <p className="small">{c.likeness}% of the three-word phrases match once numbers and dates are blanked. The line is at 70%.{" "}
        {e.copies.length > 1 && <button className="link" onClick={() => setAt((at + 1) % e.copies.length)}>Next pair ({Math.min(at, e.copies.length - 1) + 1} of {e.copies.length})</button>}</p>
    </>;
  }
  if (show === "groups") {
    const g = e.groups;
    return <p>The log has {g.runs.toLocaleString("en-GB")} runs, but only {g.cases} cases from {g.groups} {own ? "groups" : "suppliers"}. Runs of one case tend to fail
      together, and so do cases of one {own ? "group" : "supplier"}. The ranges now rest on the {g.groups} {own ? "groups" : "suppliers"}, not on the runs. {g.groups < 10 && "Below 10 groups nothing counts as proven."}</p>;
  }
  return <p>Each wrong or missing answer costs {euro(settings.wrong_cost)} to put right by hand. Add the running cost and the monthly upkeep, and
    each approach has one price per case. The simplest approach within the limits is picked, unless another is proven cheaper.</p>;
}

export function Trace({ text }: { text: string }) {
  if (!text) return <>no trace</>;
  return <span className="trace">{text.split(">").map((s, i) => {
    const [step, state = ""] = s.split("=");
    const ok = !state || state.trim().toLowerCase() === "ok";
    return <span key={i} className={ok ? "" : "bad"}>{step}{ok ? "" : `: ${state}`}</span>;
  })}</span>;
}
