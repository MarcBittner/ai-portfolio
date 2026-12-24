import { useState } from "react";
import { makePlan, overrideCost, PER_SESSION, waitingGain } from "./plan";
import { ACTIONS, claimLink, hoursWord, num, NumberField } from "./parts";
import { MIN_GROUP } from "./rules";
import type { State } from "./store";
import type { Action, Finding, Override, PlanSettings } from "./types";

const CHECKS = ["It shows people only records they may already open", "It cannot change or send anything by itself", "A named admin can switch it off"];

function Review({ f, gain, approve }: { f: Finding; gain: number; approve: () => void }) {
  const [ticked, setTicked] = useState<string[]>([]);
  return (
    <div className="review">
      <h3>{f.task}: connector still in review</h3>
      <p>{gain > 0 ? <>The pilot holds up at {hoursWord(f.holds)}. Finishing this review would add <b>{hoursWord(gain)}</b> to the plan below.</>
        : "Finishing this review would not change the plan below."}</p>
      <p className="note">Tick what you have checked yourself. This app does not look at the connector.</p>
      {CHECKS.map((c) => (
        <label key={c} className="check"><input type="checkbox" checked={ticked.includes(c)}
          onChange={() => setTicked((t) => (t.includes(c) ? t.filter((x) => x !== c) : [...t, c]))} /> {c}</label>
      ))}
      <button disabled={ticked.length < CHECKS.length} onClick={approve}>Finish the review</button>
      {ticked.length < CHECKS.length && <small> Tick all three first.</small>}
    </div>
  );
}

export function PlanPage({ state, findings, set }: { state: State; findings: Finding[]; set: (s: Partial<State>) => void }) {
  const s = state.plan;
  const plan = makePlan(findings, s);
  const change = (p: Partial<PlanSettings>) => set({ plan: { ...s, ...p } });
  const waiting = findings.filter((f) => plan.left.some((l) => l.action.blocked && l.action.task === f.task));
  const reopened = findings.filter((f) => state.approved.includes(f.task));
  const given = plan.overspend ? 0 : overrideCost(findings, s);
  const choose = (a: Action) => (
    <select aria-label={`Your choice for ${a.task}`} value={s.overrides[a.id] ?? "auto"} disabled={a.blocked}
      onChange={(e) => {
        const overrides = { ...s.overrides };
        if (e.target.value === "auto") delete overrides[a.id];
        else overrides[a.id] = e.target.value as Override;
        change({ overrides });
      }}>
      <option value="auto">Let the numbers decide</option>
      <option value="must">Do it anyway</option>
      <option value="skip">Leave it out</option>
    </select>
  );
  return (
    <>
      <h1>{plan.overspend ? `Your fixed choices need ${hoursWord(plan.overspend)} more than you have`
        : `${hoursWord(plan.used)} of your time should bring ${hoursWord(plan.gain)} back every four weeks`}</h1>
      <p className="lead">The best mix for the hours you have. Only work that holds up is ranked, and always at the cautious end of its range.</p>

      <fieldset className="bar">
        <legend>Your four weeks</legend>
        <NumberField label="Hours you can give" unit="hours" limit="hours" value={s.hours} onChange={(hours) => change({ hours })} />
        <NumberField label={`One training session, up to ${PER_SESSION} people`} unit="hours" limit="sessionHours" value={s.sessionHours} onChange={(sessionHours) => change({ sessionHours })} />
        <NumberField label={`One clinic, up to ${PER_SESSION} people`} unit="hours" limit="clinicHours" value={s.clinicHours} onChange={(clinicHours) => change({ clinicHours })} />
        <NumberField label="Come back after a clinic (your guess)" unit="%" limit="comeBack" value={s.comeBack} onChange={(comeBack) => change({ comeBack })} />
        <label className="check"><input type="checkbox" checked={s.keepComparison} onChange={(e) => change({ keepComparison: e.target.checked })} />
          Train {MIN_GROUP} people last, so there is still someone to compare with next time</label>
      </fieldset>

      {waiting.map((f) => (
        <Review key={f.task} f={f} gain={waitingGain(findings, s, f.task)} approve={() => set({ approved: [...state.approved, f.task] })} />
      ))}
      {reopened.map((f) => (
        <p key={f.task} className="done">✓ Connector review done for {f.task}. <button className="link" onClick={() => set({ approved: state.approved.filter((t) => t !== f.task) })}>Reopen the review</button></p>
      ))}

      <section>
        <h2>Do this</h2>
        {given !== 0 && <p className="warn">Your own choices give up {hoursWord(given)} every four weeks against the best plan.</p>}
        {plan.overspend > 0 && <p className="warn">Set one “Do it anyway” back, or give more hours. Nothing else fits until then.</p>}
        {plan.picked.length ? (
          <div className="scroll"><table className="stack">
            <thead><tr><th>What to do</th><th className="n">Your hours</th><th className="n">Hours back</th><th>Your choice</th></tr></thead>
            <tbody>
              {plan.picked.map((p) => (
                <tr key={p.action.id}>
                  <td className="wide"><b>{ACTIONS[p.action.kind](p.people)}</b>{p.sessions > 1 && ` in ${p.sessions} sessions`}<br />
                    <small><a href={claimLink(p.action.task)}>{p.action.task}</a>, {p.action.team}{p.people < p.action.people && `. ${p.action.people - p.people} more people must wait`}</small></td>
                  <td className="n" data-label="Your hours">{p.cost}</td>
                  <td className="n" data-label="Hours back"><b>{p.gain === null ? "not known" : num(p.gain)}</b></td>
                  <td data-label="Your choice">{choose(p.action)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        ) : <p>Nothing fits. Give more hours, or prove one claim first.</p>}
      </section>

      <section>
        <h2>Not now</h2>
        {plan.left.length ? (
          <div className="scroll"><table className="stack">
            <thead><tr><th>What waits</th><th>Why</th><th>Your choice</th></tr></thead>
            <tbody>
              {plan.left.map(({ action, why }) => (
                <tr key={action.id}>
                  <td className="wide">{ACTIONS[action.kind](action.people)}<br /><small><a href={claimLink(action.task)}>{action.task}</a>, {action.team}</small></td>
                  <td className="wide why">{why}</td>
                  <td data-label="Your choice">{choose(action)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        ) : <p>Nothing is left over.</p>}
        <p className="actions"><a className="button" href="#/note">Write the note for leaders</a></p>
      </section>

      <details>
        <summary>How the hours back are worked out</summary>
        <ul>
          <li>Training: people × their finished items in four weeks × the low end of the minutes saved × the share of people who stayed with it.</li>
          <li>Clinic: the same, with your own guess for how many come back.</li>
          <li>Stopping: the hours AI costs that team now, at the cautious end. It takes 2 of your hours.</li>
          <li>Work without proof has no number, so it is not ranked. You can still choose it.</li>
          <li>Every mix that fits your hours is compared. The highest total wins. On a tie, the one that needs less of your time.</li>
        </ul>
      </details>
    </>
  );
}
