import { useState } from "react";
import type { Choice, Inputs, System } from "./model";
import type { Plan, Row } from "./plan";
import { CHOICE, day, dollars, percent, short, weeks, whyDate } from "./words";

const FIELDS: [keyof System, string][] = [
  ["license", "First-year license ($)"], ["services", "Services to build it ($)"], ["exitFee", "Exit clause ($, empty if refused)"],
  ["choose", "Weeks to choose"], ["build", "Weeks to build"], ["validate", "Weeks to validate"], ["train", "Weeks to train"], ["lead", "Weeks before the deadline"],
  ["stopgapCost", "Stopgap per week ($)"], ["stopgapWeeks", "Stopgap lasts (weeks)"], ["loss", "Loss per week after that ($)"],
];

function Estimates({ s, onSave }: { s: System; onSave: (s: System) => string[] }) {
  const [draft, setDraft] = useState(() => Object.fromEntries(FIELDS.map(([k]) => [k, s[k] === null ? "" : String(s[k])])));
  const [errors, setErrors] = useState<string[]>([]);
  const submit = () => {
    const next = { ...s } as unknown as Record<string, unknown>;
    const bad: string[] = [];
    for (const [k, label] of FIELDS) {
      const v = draft[k].replace(/[$,\s]/g, "");
      if (v === "" && k === "exitFee") next[k] = null;
      else if (/^\d+(\.\d+)?$/.test(v)) next[k] = Number(v);
      else bad.push(`${label}: enter a number.`);
    }
    setErrors(bad.length ? bad : onSave(next as unknown as System));
  };
  return (
    <details className="estimates">
      <summary>Change the estimates</summary>
      <form onSubmit={(e) => { e.preventDefault(); submit(); }}>
        <div className="fields">
          {FIELDS.map(([k, label]) => (
            <label key={k}>{label}
              <input inputMode="decimal" maxLength={14} value={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />
            </label>
          ))}
        </div>
        {errors.length > 0 && <ul className="errors" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
        <button type="submit">Plan with these numbers</button>
      </form>
    </details>
  );
}

export function Detail({ r, s, x, plan, monday, onForce, onSave }: {
  r: Row; s: System; x: Inputs; plan: Plan; monday: string; onForce: (c: Choice | null) => void; onSave: (s: System) => string[];
}) {
  const options = (["sign", "exit", "wait"] as const).flatMap((c) => (r.options[c] ? [{ c, ...r.options[c] }] : []));
  const cheapest = Math.min(...options.map((o) => o.cost));
  const forced = x.forced[s.name];
  return (
    <div className="detail">
      <p><b>Why this date.</b> {whyDate(r, s, monday)}</p>
      {options.length > 0 && (
        <>
          <div className="scroll">
            <table className="choices">
              <thead><tr><th>Your choice</th><th>Sign by</th><th>Goes live</th><th className="num">Lost if the trial fails</th><th className="num">Whole plan, average cost</th><th /></tr></thead>
              <tbody>
                {options.map(({ c, cost, row }) => (
                  <tr key={c} className={r.choice === c ? "chosen" : ""}>
                    <th scope="row">{CHOICE[c]}{cost <= cheapest + 0.5 && <span className="tag">cheapest</span>}</th>
                    <td data-label="Sign by">{day(monday, row.sign)}</td>
                    <td data-label="Goes live">{row.late ? `${weeks(row.late)} late` : "On time"}</td>
                    <td className="num" data-label="Lost if the trial fails">{dollars(row.lossIfFail)}</td>
                    <td className="num" data-label="Whole plan, average cost">{dollars(cost)}</td>
                    <td>{r.choice === c && (forced || cost <= cheapest + 0.5) ? "In the plan" : <button onClick={() => onForce(c)}>Plan with this</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="sum">The whole-plan cost includes what each choice does to the other systems.</p>
          {s.exitFee === null && <p>The vendor sells no exit clause.</p>}
          {r.lossIfFail > 0 && (
            <p className="sum">
              Lost if the trial fails = {r.choice === "exit" ? `clause ${dollars(s.exitFee!)}` : `license ${dollars(s.license)}`} + services paid
              by the result {dollars(r.spentByResult)}. Services cost {dollars(s.services)} in total, spread evenly over {s.build + s.validate + s.train} weeks of building, validating and training.
            </p>
          )}
          {s.gated && (
            <p className="sum">
              Going live late costs {s.stopgap ? `${dollars(s.stopgapCost)} a week for up to ${weeks(s.stopgapWeeks)} (${s.stopgap}), then ` : ""}{dollars(s.loss)} a week. It counts with
              the {percent(x.chance)} chance that the trial succeeds; losses on contracts count with the {percent(1 - x.chance)} chance that it fails.
            </p>
          )}
        </>
      )}
      {forced && <p><button onClick={() => onForce(null)}>Let the plan decide again</button> Your choice costs {short(Math.max(0, plan.cost - plan.freeCost))} more on average than the cheapest plan.</p>}
      <p className="steps">
        Choose from <b>{day(monday, r.choose)}</b>, sign <b>{day(monday, r.sign)}</b>, {s.validate > 0 && <>validate from <b>{day(monday, r.validate)}</b>, </>}live <b>{day(monday, r.live)}</b>.
      </p>
      <Estimates key={JSON.stringify(s)} s={s} onSave={onSave} />
    </div>
  );
}
