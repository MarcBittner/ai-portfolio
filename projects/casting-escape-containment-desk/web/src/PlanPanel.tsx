import { useEffect, useMemo, useState, type MouseEvent } from "react";
import type { StationState } from "./core/engine";
import { makePlan, type Plan } from "./core/plan";
import { some } from "./core/record";
import type { Dataset, Settings } from "./core/types";
import { NumberField } from "./NumberField";

export const money = (n: number) => `$${n.toLocaleString("en-US")}`;
/** The second press of a double click would act on a list the reader has not seen. */
export const once = (run: () => void) => (e: MouseEvent) => void (e.detail < 2 && run());

const EXTRA = [0, 2, 4, 8, 16];

interface Props {
  ds: Dataset;
  set: Settings;
  plan: Plan;
  stations: StationState[];
  openOrders: number;
  onSet: (s: Partial<Settings>, field?: string) => void;
  onRecord: (accepted: string[], rejected: string[]) => void;
}

/** "show when the F2 drift ended" and "... began" read better as one. */
export function goals(all: string[]): string {
  const ended = all.find((g) => g.endsWith(" drift ended"));
  const began = ended?.replace("ended", "began");
  const list = began && all.includes(began) ? [...all.filter((g) => g !== ended && g !== began), began.replace("began", "began and ended")] : all;
  return list.length > 1 ? `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}` : list.join();
}

export function PlanPanel({ ds, set, plan, stations, openOrders, onSet, onRecord }: Props) {
  const [bad, setBad] = useState<Set<string>>(new Set());
  const key = plan.blades.join();
  useEffect(() => setBad(new Set()), [key]);
  const more = useMemo(
    () => {
      if (plan.refused) return [];
      const rows = EXTRA.map((h) => ({ h, p: h === 0 ? plan : makePlan(ds, set, set.hours + h) }));
      const same = (x: Plan, y: Plan) => x.lateCost === y.lateCost && x.holdAfter === y.holdAfter && x.notifyAfter === y.notifyAfter;
      return rows.filter((r, i) => i === 0 || !same(r.p, rows[i - 1].p));
    },
    [ds, set, plan],
  );
  const rejected = plan.blades.filter((s) => bad.has(s));
  const accepted = plan.blades.filter((s) => !bad.has(s));
  const flip = (s: string) => {
    const next = new Set(bad);
    if (!next.delete(s)) next.add(s);
    setBad(next);
  };
  const gain = plan.oneByOne.lateCost - plan.lateCost;
  return (
    <section className="panel" id="plan">
      <h2>Where to spend the inspection hours</h2>
      <div className="row">
        <label className="field">Station{" "}
          <select value={set.station} onChange={(e) => onSet({ station: e.target.value })}>
            {stations.map((s) => <option key={s.station}>{s.station}</option>)}
          </select>
        </label>
        <NumberField label="Hours left" value={set.hours} min={0} max={500} onChange={(hours) => onSet({ hours }, "hours")} />
        <NumberField label="Hours per blade" value={set.hoursPerBlade} min={0.05} max={24} onChange={(hoursPerBlade) => onSet({ hoursPerBlade }, "hoursPerBlade")} />
      </div>
      {plan.refused ? <p className="warn">No plan. {plan.refused}</p> : plan.blades.length === 0 ? (
        <p>{plan.orders.length === openOrders
          ? "No inspection is needed for the open orders."
          : "The desk found no inspection within these hours that lets another order leave or shortens a customer notice."}</p>
      ) : (
        <>
          <p>
            <b>Inspect {plan.blades.length === 1 ? "this blade" : `these ${plan.blades.length} blades`} on {set.station}, {+(plan.blades.length * set.hoursPerBlade).toFixed(2)} h.</b>{" "}
            {plan.rulesOut.length > 0 && <>Clean results {goals(plan.rulesOut)}. </>}
            If {plan.blades.length === 1 ? "it passes" : "all pass"}, {plan.orders.length} of {openOrders} open orders can leave, with
            {" "}{some(plan.holdAfter, "blade")} still on hold and {plan.notifyAfter} still on customer notices.
            {gain > 0 && <> Clearing blades one at a time would leave {money(gain)} more late cost.</>}
          </p>
          <p className="soft">Press a serial if that blade fails.</p>
          <div className="chips">
            {plan.blades.map((s) => (
              <button key={s} className={`chip ${bad.has(s) ? "fail" : ""}`} aria-pressed={bad.has(s)} onClick={() => flip(s)}>
                {s}{bad.has(s) ? " fails" : ""}
              </button>
            ))}
          </div>
          <button onClick={once(() => onRecord(accepted, rejected))}>
            Record results: {accepted.length} pass, {rejected.length} fail
          </button>
        </>
      )}
      {more.length === 1 && <p className="soft">Up to {EXTRA[EXTRA.length - 1]} more hours would change nothing.</p>}
      {more.length > 1 && (
        <>
          <h3>What more hours would buy</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Hours</th><th className="num">Orders out</th><th className="num">Late cost</th><th className="num">Still on hold</th><th className="num">On notice</th></tr></thead>
              <tbody>
                {more.map(({ h, p }) => (
                  <tr key={h}>
                    <td>{h === 0 ? `${set.hours} (now)` : `${+(set.hours + h).toFixed(2)}`}</td>
                    <td className="num">{p.orders.length} of {openOrders}</td><td className="num">{money(p.lateCost)}</td>
                    <td className="num">{p.holdAfter}</td><td className="num">{p.notifyAfter}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
