import type { Account } from "./App";
import type { Analysis } from "./core/analyse";
import { longDate } from "./core/dates";
import type { Edit, Plan } from "./core/plan";
import type { Settings } from "./core/types";
import { DateField, NumberField } from "./fields";
import { pct, points, verdictText } from "./view";

interface Props {
  account: Account;
  a: Analysis;
  plan: Plan;
  past: Analysis | null;
  change: (patch: Partial<Account>) => void;
  onAgree: () => void;
  onLater: (() => void) | null;
  onNext: () => void;
}

export function Fixes({ account, plan, past, change, onAgree, onLater, onNext }: Props) {
  const s = account.settings;
  const set = (patch: Partial<Settings>) => change({ settings: { ...s, ...patch }, assumed: account.assumed && !("target" in patch || "reviewDay" in patch) });
  const edit = (id: string, patch: Edit) => change({ edits: { ...account.edits, [id]: { ...account.edits[id], ...patch } } });
  const v = verdictText(plan, s);
  const agreed = new Map(account.agreed.map((g) => [g.fix.id, g.lands]));
  const same = plan.chosen.length > 0 && plan.options.every((o) => !o.chosen || agreed.get(o.fix.id) === o.lands);
  const badFreeze = (s.freezeFrom === null) !== (s.freezeTo === null) || (s.freezeFrom !== null && s.freezeTo !== null && s.freezeTo < s.freezeFrom);
  return (
    <>
      <div className={`verdict ${v.tone}`} role="status">
        <h2>{v.title}</h2>
        <p>{v.body}</p>
        {past && <p>In the {s.windowDays} days before that review, use was {pct(past.usedShare)} ({past.used} of {past.eligible}) against {pct(s.target)}.</p>}
        <div className="row">
          {plan.chosen.length > 0 && <button onClick={onAgree} disabled={same}>{same ? "Plan agreed" : "Agree this plan"}</button>}
          {onLater && <button className="quiet" onClick={onLater}>Load the log four weeks later</button>}
          <button className="quiet" onClick={onNext}>What you may say</button>
        </div>
      </div>

      <h2>What limits the plan</h2>
      <div className="inputs">
        <DateField label="Review date" value={s.reviewDay} onChange={(d) => d !== null && set({ reviewDay: d })} />
        <NumberField label="Agreed use, %" value={Math.round(s.target * 1000) / 10} min={1} max={100} step={0.5} onChange={(t) => set({ target: t / 100 })} />
        <NumberField label="Your days for this trust" value={s.daysAvailable} min={0} max={30} step={0.5} onChange={(daysAvailable) => set({ daysAvailable })} />
        <DateField label="Change freeze from" value={s.freezeFrom} onChange={(freezeFrom) => set({ freezeFrom })} />
        <DateField label="Change freeze to" value={s.freezeTo} onChange={(freezeTo) => set({ freezeTo })} />
        <NumberField label="Promised result time, minutes" value={s.promisedMinutes} min={1} max={240} onChange={(promisedMinutes) => set({ promisedMinutes })} />
      </div>
      {badFreeze && <p className="warn">The freeze needs both dates, the first one earlier. Until then it is ignored.</p>}

      <h2>Fixes the log supports</h2>
      {plan.options.length === 0 ? <p>None. No device, name, reader or delay loses enough studies to act on.</p> : (
        <div className="scroll"><table className="fixes">
          <thead><tr><th>In the plan</th><th>Fix</th><th>Who does it</th><th>Days until live</th><th>Your days</th><th>Live from</th><th>Use with this fix alone</th><th>Not possible</th></tr></thead>
          <tbody>
            {plan.options.map((o) => (
              <tr key={o.fix.id} className={o.ruledOut ? "off" : o.chosen ? "on" : ""}>
                <td data-label="In the plan">{o.chosen ? <b className="yes">Yes</b> : "No"}</td>
                <td className="wide"><b>{o.fix.title}</b><small>{o.fix.why}.</small></td>
                <td data-label="Who does it">{o.fix.owner}</td>
                <td data-label="Days until live"><NumberField hideLabel label={`Days until live: ${o.fix.title}`} value={o.fix.leadDays} min={0} max={180} onChange={(leadDays) => edit(o.fix.id, { leadDays })} /></td>
                <td data-label="Your days"><NumberField hideLabel label={`Your days: ${o.fix.title}`} value={o.fix.yourDays} min={0} max={30} step={0.5} onChange={(yourDays) => edit(o.fix.id, { yourDays })} /></td>
                <td data-label="Live from"><span>{longDate(o.lands)}{o.held && <small className="warn">Held by the change freeze</small>}</span></td>
                <td data-label="Use with this fix alone"><span><b>{pct(o.alone)}</b><small>{points(plan.base, o.alone)}</small></span></td>
                <td data-label="Not possible"><input type="checkbox" aria-label={`Not possible: ${o.fix.title}`} checked={o.ruledOut} onChange={(e) => edit(o.fix.id, { ruledOut: e.target.checked })} /></td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
      {plan.options.some((o) => o.fix.kind === "display") && (
        <div className="row assume">
          <NumberField label="Assumed share opened once results show on screen, %" value={Math.round(s.displayOpenRate * 100)} min={1} max={100} onChange={(d) => set({ displayOpenRate: d / 100 })} />
          <p className="hint">This is an assumption, not a figure from the log. Replace it with what you saw at a trust like this one.</p>
        </div>
      )}
      <details>
        <summary>How the estimate works</summary>
        <ul>
          <li>The review counts the {s.windowDays} days before the review date. A fix counts only from the day it is live.</li>
          <li>A study saved at one step can still be lost at a later one, so gains do not simply add up.</li>
          <li>Training lifts a reader to the site's middle reader, not to perfect. A reader who never opened a result needs access first.</li>
          <li>The plan is the set of fixes with the fewest of your days that reaches the agreed use. The number and mix of studies is taken to stay the same.</li>
        </ul>
      </details>
    </>
  );
}
