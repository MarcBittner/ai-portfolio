import { useState } from "react";
import { NumberField, NumberInput } from "./Detail";
import { agentsProblem, DESK_NAME, RULES } from "./model/plan";
import { fromText, toText } from "./model/table";
import { DESKS, type Quarter, type Team } from "./model/types";

export function Inputs({ q, edit }: { q: Quarter; edit: (q: Quarter) => void }) {
  const team = (t: Team, p: Partial<Team>) => edit({ ...q, teams: q.teams.map((x) => (x.id === t.id ? { ...x, ...p } : x)) });
  const cell = (t: Team, k: Exclude<keyof Team, "id">, max: number, min = 0) => (
    <td><NumberInput label={`${t.id}: ${k}`} min={min} max={max} value={t[k]} set={(n) => team(t, { [k]: n })} /></td>
  );
  return (
    <section className="card">
      <h2>What the quarter has to work with</h2>
      <h3>Review hours a week</h3>
      <div className="row">
        {DESKS.map((d) => <NumberField key={d} label={DESK_NAME[d]} value={q.hours[d]} max={2000} set={(n) => edit({ ...q, hours: { ...q.hours, [d]: n } })} />)}
        <NumberField label="Weeks in the quarter" value={q.weeks} min={1} max={26} set={(n) => edit({ ...q, weeks: n })} />
        <NumberField label="Build work runs over by, %" value={q.overrun} max={100} set={(n) => edit({ ...q, overrun: n })} />
        <NumberField label="Changes you can absorb" value={q.maxMoves} max={3} set={(n) => edit({ ...q, maxMoves: n })} />
      </div>
      <h3>Teams and their agent pilots</h3>
      <div className="scroll">
        <table className="teams">
          <thead>
            <tr><th>Team</th><th>Engineers</th><th>On live support</th><th>Smallest safe size</th><th>Items finished a month, before</th><th>with agents</th><th>Failed changes %, before</th><th>with agents</th><th>Agents this quarter</th></tr>
          </thead>
          <tbody>{q.teams.map((t) => {
            const why = agentsProblem(t);
            return (
              <tr key={t.id}>
                <th scope="row">{t.id}</th>
                {cell(t, "engineers", 200)}{cell(t, "live", 200)}{cell(t, "smallest", 200)}
                {cell(t, "finishedBefore", 1000, 1)}{cell(t, "finishedWith", 1000, 1)}{cell(t, "failedBefore", 100)}{cell(t, "failedWith", 100)}
                <td className={why ? "out" : "in"} title={why}>{why ? "Not yet" : "Allowed"}</td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      <p className="quiet">
        Rules the planner uses: at most {RULES.engineersPerLaunch} engineers on one launch. People who change team give nothing for {RULES.settleWeeks} weeks.
        Agents write ordinary code only, never health logic, and only where failed changes rose by {RULES.failurePoints} point or less.
        Medical wording adds {RULES.submissionHours} Regulatory hours and {RULES.agencyWeeks} weeks at the agency. A release takes {RULES.releaseWeeks} weeks.
      </p>
    </section>
  );
}

export function OwnQuarter({ q, load, close }: { q: Quarter; load: (q: Quarter) => void; close: () => void }) {
  const [text, setText] = useState(() => toText(q));
  const [errors, setErrors] = useState<string[]>([]);
  const box = (key: keyof typeof text, label: string, rows: number) => (
    <label className="wide">{label}
      <textarea className="sheet" rows={rows} wrap="off" spellCheck={false} value={text[key]} onChange={(e) => setText({ ...text, [key]: e.target.value })} />
    </label>
  );
  const submit = () => {
    const r = fromText(text, q);
    setErrors(r.errors);
    if (r.quarter) load(r.quarter);
  };
  return (
    <section className="card own">
      <h2>Use my own quarter</h2>
      <p>Paste rows from a spreadsheet, or edit the ones below. They stay in this browser until you write a note, which sends names and reasons to the server.</p>
      <p className="quiet">Weeks are engineer-weeks left. Hours are review hours left. Reach is members a month. Lifts are in percentage points. Leave the four beta columns empty if there was no beta.</p>
      {box("launches", "Launches", 9)}
      {box("teams", "Teams", 5)}
      {box("desks", "Review desks", 5)}
      {errors.length > 0 && <ul className="errors" role="alert">{errors.slice(0, 8).map((e, i) => <li key={i}>{e}</li>)}{errors.length > 8 && <li>and {errors.length - 8} more</li>}</ul>}
      <div className="row"><button className="primary" onClick={submit}>Load these rows</button><button onClick={close}>Close</button></div>
    </section>
  );
}
