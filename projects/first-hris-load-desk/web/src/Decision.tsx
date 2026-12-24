import { useState } from "react";
import type { TabProps } from "./App";
import { bringWednesday, hadWednesday, isSample, putBack } from "./core/desk";
import { money } from "./core/dates";
import { CAUSE, KIND_NAME, SRC_NAME } from "./core/policy";
import type { SystemCount } from "./core/types";
import { QuestionCard } from "./QuestionCard";
import { and, NumberBox, plural, Tag } from "./ui";

function SystemBox({ s, open, toggle }: { s: SystemCount; open: boolean; toggle: () => void }) {
  return (
    <button className="sys" aria-expanded={open} onClick={toggle}>
      <span>{SRC_NAME[s.src]} says</span>
      <b>{s.says}</b>
      <span className="small muted">{s.missing} missing, {s.extra} to remove</span>
    </button>
  );
}

export function Decision({ desk, state, change, toFile }: TabProps & { toFile: () => void }) {
  const { roster, plan } = desk;
  const [sys, setSys] = useState<string>("");
  const [open, setOpen] = useState<string>("");
  const s = roster.systems.find((x) => x.src === sys);
  const by = (v: string) => plan.divisions.filter((d) => d.verdict === v);
  const ready = by("ready"), can = by("can"), next = by("next").filter((d) => d.size);
  const inPlan = new Set(can.flatMap((d) => d.answer)), toHold = new Set(can.flatMap((d) => d.hold));
  const advice = (q: (typeof roster.questions)[number]) => (inPlan.has(q.key) ? 0 : q.people.some((p) => toHold.has(p)) ? 1 : 2);
  const list = [...roster.questions].sort((a, b) => Number(!!b.reopened) - Number(!!a.reopened) || advice(a) - advice(b) || b.atRisk - a.atRisk);
  const jobs = roster.people.flatMap((p) => p.jobs);
  const answers = Object.keys(state.answers).length, held = Object.keys(state.holds).length;
  const going = ready.length + can.length;

  return (
    <>
      <section className="verdict" aria-live="polite">
        <div>
          <h2>{going ? `You can load ${going} of ${plural(ready.length + can.length + next.length, "division")}: ${can.length ? "up to " : ""}${plan.loads} of ${plural(plan.total, "person", "people")}` : "Load nothing yet"}</h2>
          <p>
            {ready.length ? `Ready now: ${and(ready.map((d) => d.id))}. ` : "No division is ready. "}
            {can.length ? `Ready after the ${plural(list.filter((q) => advice(q) < 2).length, "step")} marked below: ${and(can.map((d) => d.id))}. ` : ""}
            {next.length ? `Next load: ${and(next.map((d) => d.id))}.` : ""}
          </p>
          {!plan.exact && <p className="small">There are too many open questions to weigh every combination. This plan fits the time, and a better one may exist.</p>}
        </div>
        <div className="acts">
          {list.length > 0 && <button className="main" onClick={() => { setOpen(list[0].key); document.getElementById("ask")!.scrollIntoView(); }}>Go to the first question</button>}
          <button className={list.length ? "" : "main"} disabled={!ready.length} onClick={toFile}>{ready.length ? `Open the load file, ${plural(plan.loadsNow, "person", "people")}` : "No load file yet"}</button>
          {isSample(state) && !hadWednesday(state) && <button onClick={() => change(bringWednesday)}>Bring in Wednesday's payroll export</button>}
        </div>
      </section>

      {desk.fileChanges.length > 0 && <p className="alert" role="status">The load file you downloaded is out of date. {desk.fileChanges.slice(0, 4).join(". ")}{desk.fileChanges.length > 4 ? `, and ${desk.fileChanges.length - 4} more` : ""}.</p>}
      {desk.arrival && (
        <p className="news" role="status">
          New export for {SRC_NAME[desk.arrival.file as keyof typeof SRC_NAME]}: {plural(desk.arrival.changed.length, "row")} changed{desk.arrival.changed.length ? ` (${and(desk.arrival.changed.slice(0, 6))}${desk.arrival.changed.length > 6 ? " and others" : ""})` : ""}, {desk.arrival.added.length} added{desk.arrival.added.length ? ` (${and(desk.arrival.added.slice(0, 6))}${desk.arrival.added.length > 6 ? " and others" : ""})` : ""}, {desk.arrival.removed.length} removed.{" "}
          {desk.arrival.reopened.length ? <b>{plural(desk.arrival.reopened.length, "answer")} no longer {desk.arrival.reopened.length === 1 ? "holds" : "hold"}: {and(desk.arrival.reopened)}. </b> : Object.keys(state.answers).length ? "Every answer still holds. " : ""}
        </p>
      )}

      <section aria-labelledby="count">
        <h2 id="count">How many people work here? Four systems, {new Set(roster.systems.map((x) => x.says)).size === 1 ? "one answer" : "different answers"}</h2>
        <div className="systems">
          {roster.systems.map((x) => <SystemBox key={x.src} s={x} open={sys === x.src} toggle={() => setSys(sys === x.src ? "" : x.src)} />)}
          <div className="sys roster"><span>One roster</span><b>{roster.low === roster.high ? roster.high : `${roster.low} to ${roster.high}`}</b><span className="small">{roster.low === roster.high ? "settled" : `until ${plural(roster.questions.length, "question")} ${roster.questions.length === 1 ? "is" : "are"} answered`}</span></div>
        </div>
        {s && (
          <p className="walk">
            {SRC_NAME[s.src]}: {s.says} listed, less {s.extra} to remove{s.extraNames.length ? ` (${and(s.extraNames)})` : ""}, plus {s.byDesign} it never holds
            {s.src === "payroll" ? " (contractors)" : s.src === "ledger" ? " (employees)" : ""}, plus {s.missing} missing{s.missingNames.length ? ` (${and(s.missingNames)})` : ""}, makes {s.roster}{roster.low < roster.high ? ", if everybody in doubt works here" : ""}.
          </p>
        )}
      </section>

      <section aria-labelledby="div">
        <h2 id="div">Which divisions can load in the time people have</h2>
        <div className="budget">
          <NumberBox label="Payroll officer has" unit="minutes" min={0} max={2400} value={state.policy.payrollMinutes} onChange={(n) => change((x) => ({ ...x, policy: { ...x.policy, payrollMinutes: n } }))} />
          <NumberBox label="People coordinator has" unit="minutes" min={0} max={2400} value={state.policy.peopleMinutes} onChange={(n) => change((x) => ({ ...x, policy: { ...x.policy, peopleMinutes: n } }))} />
          <p className="small muted">Used so far: payroll {plan.use.payroll}, people {plan.use.people}. Change the minutes and the advice is worked out again.</p>
        </div>
        <div className="scroll">
          <table className="cards">
            <thead><tr><th>Division</th><th className="n">People</th><th className="n">Questions</th><th className="n">Payroll minutes</th><th className="n">People minutes</th><th>Ops partner minutes</th><th>Advice</th></tr></thead>
            <tbody>
              {plan.divisions.map((d) => (
                <tr key={d.id}>
                  <th scope="row">{d.id}</th>
                  <td className="n" data-label="People">{d.size}</td><td className="n" data-label="Questions">{d.open}</td><td className="n" data-label="Payroll minutes">{d.minutes.payroll}</td><td className="n" data-label="People minutes">{d.minutes.people}</td>
                  <td className="partner" data-label="Ops partner minutes"><span className="small">needs {d.minutes.partner} of</span> <NumberBox hideLabel label={`Minutes of the ops partner in ${d.id}`} min={0} max={2400} value={state.policy.partnerMinutes[d.id] ?? desk.data.divisions.find((x) => x.id === d.id)!.minutes} onChange={(n) => change((x) => ({ ...x, policy: { ...x.policy, partnerMinutes: { ...x.policy.partnerMinutes, [d.id]: n } } }))} /></td>
                  <td className="advice">
                    <Tag kind={d.verdict}>{d.verdict === "ready" ? "Ready to load" : d.verdict === "can" ? "Can make it" : "Next load"}</Tag>{" "}
                    {d.verdict === "can" ? `${d.answer.length ? `Answer ${d.answer.length}` : ""}${d.answer.length && d.hold.length ? " and " : ""}${d.hold.length ? `${d.answer.length ? "hold" : "Hold"} out ${and(d.hold.map((k) => roster.people.find((p) => p.key === k)!.name))}, paid by hand this run` : ""}. Loads ${d.loads}.` : d.reason}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="ask">
        <h2 id="ask">{list.length ? `What to ask, and whom, in this order (${list.length})` : "Nothing left to ask"}</h2>
        {(answers > 0 || held > 0) && <p className="news">{plural(answers, "answer")} given, {held} held out. {going ? `${can.length ? "Up to " : ""}${plan.loads} of ${plural(plan.total, "person", "people")} can load.` : "Nothing can load yet."} Minutes left: payroll {plan.left.payroll}, people {plan.left.people}.</p>}
        {list.map((q) => <QuestionCard key={q.key} q={q} desk={desk} state={state} change={change} open={open === q.key} toggle={() => setOpen(open === q.key ? "" : q.key)} advice={(["ask", "hold", "later"] as const)[advice(q)]} />)}
        {(answers > 0 || held > 0) && (
          <details>
            <summary>Answers so far ({answers}), held out ({held})</summary>
            <ul className="plain">
              {Object.values(state.answers).map((a) => (
                <li key={a.key}>{KIND_NAME[a.kind]} <b>{a.who}</b>: {a.label}. {a.spent} minutes.{roster.unused.includes(a.key) ? " No longer needed, the systems agree or the person is gone." : roster.questions.some((q) => q.key === a.key) ? " Open again." : ""}{" "}
                  <button className="link" onClick={() => change((x) => { const { [a.key]: _, ...answers } = x.answers; return { ...x, answers }; })}>Take back</button></li>
              ))}
              {Object.values(state.holds).map((h) => <li key={h.id}>Held out: <b>{h.who}</b>, {h.division}. <button className="link" onClick={() => change((x) => putBack(x, h.id))}>Put back</button></li>)}
            </ul>
          </details>
        )}
      </section>

      {desk.causes.length > 0 && (
        <section aria-labelledby="why">
          <h2 id="why">Which broken process to fix first</h2>
          <p className="muted">The open questions, grouped by the hand-over behind them. The one with most pay in doubt in a fortnight comes first.</p>
          <div className="scroll">
            <table className="cards">
              <thead><tr><th>What goes wrong today</th><th className="n">Cases</th><th className="n">Minutes to clean</th><th className="n">Pay in doubt</th><th>Change that stops it</th></tr></thead>
              <tbody>{desk.causes.map((c) => <tr key={c.kind}><th scope="row">{CAUSE[c.kind].broken}</th><td className="n" data-label="Cases">{c.people}</td><td className="n" data-label="Minutes to clean">{c.minutes}</td><td className="n" data-label="Pay in doubt">{money(c.atRisk)}</td><td className="wide" data-label="Change that stops it">{CAUSE[c.kind].fix}</td></tr>)}</tbody>
            </table>
          </div>
        </section>
      )}
      {(jobs.length > 0 || roster.loginsToClose.length > 0) && (
        <section className="two">
          {jobs.length > 0 && <div><h2>Jobs your answers create</h2><ul>{jobs.map((j) => <li key={j}>{j}</li>)}</ul></div>}
          {roster.loginsToClose.length > 0 && <div><h2>Logins to close today</h2><ul>{roster.loginsToClose.map((l) => <li key={l.login}><b>{l.login}</b>: {l.why}.</li>)}</ul></div>}
        </section>
      )}
    </>
  );
}
