import { useState } from "react";
import type { Change, Decision, Kind, Plan, Result, Team } from "./types";
import { TEAMS } from "./types";
import { count, day, dollars, pct } from "./view";

export function Row({ d, change, plan, result, index, isThursday, onLock, onReach }: {
  d: Decision; change: Change; plan: Plan; result: Result; index: number; isThursday: boolean;
  onLock: (k: Kind | null) => void; onReach: (n: number) => void;
}) {
  const found = result.builds.map((b) => ({ name: b.name, cell: b.cells[index]! }));
  const broken = found.filter((f) => f.cell.problems.length);
  const reasons = [...new Set(broken.flatMap((f) => f.cell.problems.map((p) => `${p.path} ${p.why}`)))];
  const unproven = found.filter((f) => f.cell.unproven.length);
  const already = found.filter((f) => f.cell.already.length);
  const days = (o: Decision["options"][number]) =>
    TEAMS.filter((t: Team) => o.days[t]).map((t) => count(o.days[t]!, `${t} day`)).join(", ") || "none this week";

  return (
    <div className="inside">
      {(d.kind === "patch" || d.patched_pct !== null) && (
        <Thursday key={d.patched_pct ?? "none"} d={d} plan={plan} onReach={onReach} />
      )}
      <h3>Why it breaks</h3>
      {reasons.length === 0 ? <p>Every app version can read the changed response.</p> : (
        <ul>
          {reasons.map((r) => {
            const who = broken.filter((f) => f.cell.problems.some((p) => `${p.path} ${p.why}` === r)).map((f) => f.name);
            const [path, ...rest] = r.split(" ");
            return <li key={r}><b>{who.join(", ")}</b>: <code>{path}</code> {rest.join(" ")}. The user loses {change.loses || "the screen"}.</li>;
          })}
        </ul>
      )}
      {unproven.length > 0 && <p>Not shown by this sample: {unproven[0]!.cell.unproven.join(", ")}. The list in the response is empty, so nothing could be checked.</p>}
      {already.length > 0 && <p>Already broken before this change on {already.map((f) => f.name).join(", ")}: not counted here.</p>}
      <div className="pair">
        <figure><figcaption>{change.endpoint} today</figcaption><pre>{JSON.stringify(change.before, null, 1)}</pre></figure>
        <figure><figcaption>{change.endpoint} after</figcaption><pre>{JSON.stringify(change.after, null, 1)}</pre></figure>
      </div>

      <h3>Its ways out</h3>
      <div className="scroll">
        <table className="ways">
          <thead><tr><th scope="col">Way out</th><th scope="col">Lose a screen, at most</th><th scope="col">Brings in</th><th scope="col">Lost use</th><th scope="col">Work</th><th scope="col">Worth</th><th scope="col">Days this week</th><th scope="col">Why not</th><th scope="col"><span className="sr">Choose</span></th></tr></thead>
          <tbody>
            {d.options.map((o) => (
              <tr key={o.kind} className={o.chosen ? "chosen" : ""}>
                <th scope="row">{o.label}{o.until && <small>{o.kind === "keep" ? "old one goes " : "until "}{day(o.until)}</small>}</th>
                <td>{pct((100 * o.people_peak) / result.users_now)}</td><td>{dollars(o.value)}</td><td>{dollars(-o.harm)}</td><td>{dollars(-o.work)}</td>
                <td><b>{dollars(o.score)}</b></td><td>{days(o)}</td><td className="why">{o.chosen ? "In the plan" : o.verdict}</td>
                <td>{!isThursday && (o.chosen
                  ? d.locked && <button onClick={() => onLock(null)}>Back to the advice</button>
                  : <button onClick={() => onLock(o.kind)} aria-label={`Choose: ${o.label}`}>Choose</button>)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">Money covers {count(plan.weeks, "week")}. Lost use is the people who lose the screen, week by week, times ${change.loss_per_user_week.toFixed(2)} each. A day of work is {dollars(plan.day_cost)}.</p>
    </div>
  );
}

function Thursday({ d, plan, onReach }: { d: Decision; plan: Plan; onReach: (n: number) => void }) {
  const [text, setText] = useState(String(d.patched_pct ?? ""));
  const n = Number(text);
  const ok = text.trim() !== "" && n >= 0 && n <= 100;
  const go = d.patched_pct !== null && d.kind === "ship";
  return (
    <div className={`thursday ${d.patched_pct === null ? "" : go ? "go" : "hold"}`}>
      <h3>Thursday check: did the patch arrive?</h3>
      <p>The patch goes out first. The server changes only after enough phones have it
        {d.needs_reach !== null ? <>: <b>{d.needs_reach}%</b> of the phones on versions that break and can be patched.</> : <>. With the other decisions as they are, no reach is enough.</>}</p>
      <div className="buttons">
        <button onClick={() => onReach(45)}>Stalled at 45%</button>
        <button onClick={() => onReach(plan.patch_reach_pct)}>Reached {plan.patch_reach_pct}%</button>
        <label>Or your figure, % <input inputMode="decimal" value={text} aria-invalid={text !== "" && !ok} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && ok) onReach(n); }} /></label>
        <button disabled={!ok} onClick={() => onReach(n)}>Check</button>
      </div>
      {d.patched_pct !== null && (
        <p><strong>{go ? `Go. ${d.patched_pct}% have the patch, so the server can change.`
          : `Hold the server change. Only ${d.patched_pct}% have the patch.`}</strong>{" "}
          {!go && `Switched on now, ${d.options.find((o) => o.kind === "ship")?.verdict} `}
          {!go && (d.kind === "wait" && d.until ? `New plan: wait until ${day(d.until)}. By then enough people have updated or have the patch.`
            : d.kind === "drop" ? "New plan: leave it out. No date in this plan is safe." : `New plan: ${d.label.toLowerCase()}.`)}</p>
      )}
    </div>
  );
}
