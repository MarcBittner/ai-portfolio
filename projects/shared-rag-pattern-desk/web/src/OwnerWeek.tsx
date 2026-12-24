import { useEffect, useState } from "react";
import type { Inputs, Result } from "./api";
import { hours, plural } from "./words";

export function OwnerWeek({ r, owner, request, change }: { r: Result; owner: number; request: number; change: (p: Partial<Inputs>) => void }) {
  const x = r.replay;
  const move = r.teams.reduce((s, t) => s + t.move.hours, 0);
  const total = x.owner_hours + x.team_hours;
  const saved = x.today_hours - total;
  return (
    <section id="owner">
      <h2>3. The week of whoever owns the shared parts</h2>
      <p className="hint">Last quarter's fixes are played again under this plan. A fault in a shared part goes to the owner, one after
        the other, and is fixed once for all teams. The team fixes a fault in a part it kept.</p>
      <div className="row inputs">
        <NumberField label="Hours the owner has each week" value={owner} min={0} max={40} set={(v) => change({ owner: v })} />
        <NumberField label="Hours for one shared fix, with all teams' tests" value={request} min={0.5} max={40} set={(v) => change({ request: v })} />
      </div>
      <div className="scroll"><table className="cards">
        <thead><tr><th>12 weeks</th><th className="n">Owner</th><th className="n">Teams</th><th className="n">Together</th><th>Waiting</th></tr></thead>
        <tbody>
          <tr><td>As it was</td><td className="n" data-l="Owner">0</td><td className="n" data-l="Teams">{hours(x.today_hours)}</td><td className="n" data-l="Together">{hours(x.today_hours)}</td><td>Nobody waits for an owner</td></tr>
          <tr><td><b>With this plan</b></td><td className="n" data-l="Owner">{hours(x.owner_hours)}</td><td className="n" data-l="Teams">{hours(x.team_hours)}</td>
            <td className="n" data-l="Together"><b>{hours(total)}</b></td>
            <td className={x.overloaded ? "bad" : ""}>{x.requests === 0 ? "No request to an owner" : <>{plural(x.requests, "request")}, {[
              x.longest_wait > 0 && `longest wait ${plural(x.longest_wait, "week")}`,
              x.unfinished > 0 && `${x.unfinished} not done after week 12`,
            ].filter(Boolean).join(", ") || "each done in the week it came"}</>}</td></tr>
        </tbody>
      </table></div>
      <p>{x.overloaded && <b className="bad">A team should not wait longer than a week, and no backlog should be left. Share fewer parts, or give the owner more hours. </b>}
        Moving all teams costs {hours(move)} once. {saved > 0
          ? `The plan saves ${hours(saved)} a quarter, so in hours alone it pays back in ${plural(Math.ceil(move / saved), "quarter")}.`
          : "In hours alone it does not pay back."}{x.repeats > 0 && ` ${plural(x.repeats, "repeated fix", "repeated fixes")} would not have been needed.`}</p>
    </section>
  );
}

function NumberField({ label, value, min, max, set }: { label: string; value: number; min: number; max: number; set: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const ok = text.trim() !== "" && n >= min && n <= max;
  return (
    <label>{label}
      <input type="number" inputMode="decimal" min={min} max={max} step="0.5" value={text} aria-invalid={!ok}
        onChange={(e) => { setText(e.target.value); const v = Number(e.target.value); if (e.target.value.trim() !== "" && v >= min && v <= max) set(v); }} />
      {!ok && <small className="bad">A number from {min} to {max}. Still using {value}.</small>}
    </label>
  );
}
