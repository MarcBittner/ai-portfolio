import { useState } from "react";
import type { Held, Rule, State, Week } from "./types";
import { money, when } from "./view";

type Props = { state: State; busy: string; onRun: (scenario: string) => void; onRelease: () => void; onFix: (r: Rule) => void };

export function WeekPanel({ state, busy, onRun, onRelease, onFix }: Props) {
  const [scenario, setScenario] = useState("fault");
  const { week } = state;
  return (
    <section className="week" id="week">
      <h2>The next 7 days</h2>
      {week && <Ran key={`${week.version}-${week.scenario}`} week={week} state={state} busy={busy} onRelease={onRelease} onFix={onFix} />}
      {week?.alarm?.kind !== "fault" && <>
        <p>{week ? "Try another event. " : ""}Run the coming week through the live rules (v{state.live}). Each rule has a tripwire: twice its busiest 24 hours in the past 12 weeks.</p>
        <div className="row">
          <label className="pick">What happens <select value={scenario} onChange={(e) => setScenario(e.target.value)}>
            {Object.entries(state.scenarios).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select></label>
          <button className="primary" disabled={!!busy} onClick={() => onRun(scenario)}>Run the next 7 days</button>
        </div>
      </>}
    </section>
  );
}

const real = (held: Held[], release: boolean) => held.filter((h) => h.release === release && h.real).length;

function Ran({ week, state, busy, onRelease, onFix }: Omit<Props, "onRun"> & { week: Week }) {
  const ids = Object.keys(week.limits);
  const [picked, setPicked] = useState(week.alarm?.rule_id ?? ids[ids.length - 1] ?? "");
  const a = week.alarm;
  const fixed = a?.fix && state.policy.some((r) => r.id === a.rule_id);
  return (
    <>
      {!a && <p className="lead ok"><b>No rule passed its limit.</b> v{week.version} handled {week.total.toLocaleString("en-US")} cash-outs and held or refused {week.stopped}.</p>}
      {a?.kind === "attack" && <p className="lead alert"><b>{when(a.at)}, {a.at.slice(11)}: {a.rule_name} hit {a.hits} cash-outs in 24 hours. Its limit is {a.limit}.</b> {a.signal
          ? `"${a.signal.label}" is past its 12 week record, but that is what this rule hunts, so it may be a bigger farm.`
          : "Every number behind the rule is inside its 12 week range, so this looks like a real ring and not a fault."} The rule stays on and nothing is released.</p>}
      {a?.kind === "fault" && a.signal && <>
        <p className="lead alert"><b>{when(a.at)}, {a.at.slice(11)}: {a.rule_name} hit {a.hits} cash-outs in 24 hours. Its limit is {a.limit}.</b>{" "}
          "{a.signal.label}" reached {a.signal.now} on one phone ID. In 12 weeks it never passed {a.signal.history_max}. So the ID looks broken, and
          the rule was taken out at once. Left on, it would have hit {a.avoided_real} more cash-outs by real users by Sunday.</p>
        <div className="row">
          {week.released
            ? <p className="done"><b>Released {week.released.count} cash-outs, {money(week.released.amount)}.</b> {week.released.kept} stay held: their phone ID is in the normal range. The sample knows who is real: {real(a.held, true)} of the {a.release_count} released, and {real(a.held, false)} of the {week.released.kept} still held.</p>
            : <button className="primary" disabled={!!busy} onClick={onRelease}>Release {a.release_count} wrongly held cash-outs</button>}
          {a.fix && !fixed && <button className={week.released ? "primary" : "quiet"} onClick={() => onFix(a.fix!)}>Open the fix</button>}
        </div>
      </>}
      <label>Rule <select value={picked} onChange={(e) => setPicked(e.target.value)}>
        {ids.map((id) => <option key={id} value={id}>{week.names[id]}</option>)}
      </select></label>
      <Days week={week} id={picked} />
      {a && <details>
        <summary>The {a.held.length} cash-outs that only {a.rule_name} held in those 24 hours</summary>
        <div className="scroll"><table>
          <thead><tr><th>Cash-out</th><th>Account</th><th>Phone ID</th><th>Accounts on it by now</th><th className="num">Amount</th><th>Decision</th><th>Who it really was</th></tr></thead>
          <tbody>{a.held.map((h) => (
            <tr key={h.cashout_id}><td>{h.cashout_id}</td><td>{h.account_id}</td><td>{h.phone}</td><td>{h.accounts_on_phone}</td>
              <td className="num">${h.amount.toFixed(2)}</td><td>{h.release ? (week.released ? "released" : "release") : "stays held"}</td><td>{h.real ? "real user" : "fraud"}</td></tr>
          ))}</tbody>
        </table></div>
      </details>}
    </>
  );
}

function Days({ week, id }: { week: Week; id: string }) {
  if (!id) return null;
  const limit = week.limits[id];
  const top = Math.max(limit, ...week.days.map((d) => d.hits[id])) * 1.12;
  const cut = week.days.some((d) => d.acted[id] !== null);
  return (
    <figure>
      <figcaption>Cash-outs hit per day by {week.names[id]}{cut && <span className="legend"><i className="acted" /> hit <i className="spared" /> would have been hit, rule already out</span>}</figcaption>
      <div className="days">
        <div className="line" style={{ bottom: `${(limit / top) * 100}%` }}><span>limit in any 24 hours: {limit}</span></div>
        {week.days.map((d) => {
          const all = d.hits[id], acted = d.acted[id] ?? all;
          return (
            <div className="day" key={d.date} title={`${when(d.date)}: ${acted} hit${all > acted ? `, ${all - acted} spared` : ""}`}>
              <div className="bars">
                <b>{all}</b>
                {all > acted && <i className="spared" style={{ height: `${((all - acted) / top) * 100}%` }} />}
                {acted > 0 && <i className="acted" style={{ height: `${(acted / top) * 100}%` }} />}
              </div>
            </div>
          );
        })}
      </div>
      <div className="dates">{week.days.map((d) => <span key={d.date}>{when(d.date)}</span>)}</div>
    </figure>
  );
}
