import { useEffect, useMemo, useRef } from "react";
import type { Change } from "./App";
import { judgePilot, lostWithout, priceOfPromise, totalWeeks, type Call, type Decision } from "./engine";
import { CALLS, money, moveLine, num, ORDER, perFile, priceLine, reason, reopenLine, wks } from "./explain";
import { NumberField } from "./fields";
import type { State } from "./store";
import type { Arm, Evidence, Lock, Pilot, Work } from "./types";

interface Props { state: State; c: Decision; open: string | null; setOpen: (n: string | null) => void; change: Change }

export function Decisions({ state, c, open, setOpen, change }: Props) {
  const kind = c.calls.find((k) => k.name === open)?.call;
  const was = useRef({ open, kind });
  useEffect(() => {
    // The row changes group when its call changes, so follow it.
    if (open && was.current.open === open && was.current.kind !== kind) document.getElementById(`work-${open}`)?.scrollIntoView({ block: "start" });
    was.current = { open, kind };
  }, [open, kind]);

  return (
    <div className="calls">
      {!c.plan.ok && <p className="small">Until the plan is mended, this shows the best use of the weeks without what does not fit.</p>}
      {ORDER.map((k) => {
        const rows = c.calls.filter((x) => x.call === k);
        if (!rows.length) return null;
        return (
          <section key={k} className={`group ${k}`}>
            <h2>{CALLS[k].head}</h2>
            {rows.map((x) => <Row key={x.name} call={x} {...{ state, c, change }} open={open === x.name} toggle={() => setOpen(open === x.name ? null : x.name)} />)}
          </section>
        );
      })}
    </div>
  );
}

function Row({ call, state, c, change, open, toggle }: { call: Call; open: boolean; toggle: () => void } & Omit<Props, "open" | "setOpen">) {
  const w = state.data.work.find((x) => x.name === call.name)!;
  const counted = c.model.counted[w.name];
  return (
    <article id={`work-${w.name}`} className={open ? "open" : ""}>
      <button className="row" aria-expanded={open} onClick={toggle}>
        <span className="tag">{CALLS[call.call].tag}</span>
        <span className="what">
          <b>{w.name}</b>{w.sponsor && <small> asked by {w.sponsor}</small>}
          {w.mustBy > 0 && <small className="pin">Date fixed</small>}
          {state.locks[w.name] === "promise" && <small className="pin">Promised</small>}
          <span>{reason(state.data, c, call)}</span>
        </span>
        <span className="nums">
          <span><small>Claimed a year</small>{w.claim ? money(w.claim) : "none"}</span>
          <span><small>Counted</small>{w.claim || counted ? money(counted) : "repair"}</span>
          <span><small>Weeks</small>{num(totalWeeks(w))}</span>
        </span>
      </button>
      {open && <Detail {...{ w, call, state, c, change }} />}
    </article>
  );
}

function Detail({ w, call, state, c, change }: { w: Work; call: Call } & Omit<Props, "open" | "setOpen">) {
  const { data, locks } = state;
  const early = ["fund", "span"].includes(call.call);
  const price = useMemo(() => (c.plan.ok ? priceOfPromise(data, locks, w.name, c.plan) : null), [data, locks, w.name, c]);
  const reopen = useMemo(() => (c.plan.ok ? reopenLine(data, c, w.name) : ""), [data, c, w.name]);
  const worth = useMemo(() => (c.plan.ok && early ? lostWithout(data, locks, w.name, c.plan) : null), [data, locks, w.name, c, early]);
  const pilot = data.pilots.find((p) => p.work === w.name);
  const lock = locks[w.name];
  const inPlan = early || call.call === "next";

  const setLock = (l: Lock | null) => {
    const { [w.name]: _, ...rest } = locks;
    change(l === "promise" ? `You promised "${w.name}" this quarter.` : l === "out" ? `You took "${w.name}" out.` : `"${w.name}" is back to the best plan.`, { data, locks: l ? { ...rest, [w.name]: l } : rest });
  };
  const edit = (text: string, next: Partial<Work>) => change(text, { data: { ...data, work: data.work.map((x) => (x === w ? { ...w, ...next } : x)) }, locks });

  return (
    <div className="detail">
      <div>
        <h3>{early ? "What it brings" : "If you say yes this quarter"}</h3>
        {early && worth && <p>{worth.worth >= 0
          ? `Without it the best plan would be worth ${worth.exact ? "" : "roughly "}${money(worth.worth)} less.`
          : `Without it the plan would be worth ${worth.exact ? "" : "roughly "}${money(-worth.worth)} more. It is in because ${w.mustBy ? "the date is fixed" : "you promised it"}.`}</p>}
        {!early && price && <p>{priceLine(data, c, w.name, price)}</p>}
        {!early && price?.ok && price.moves.length > 0 && <ul>{price.moves.map((m) => <li key={m.name}>{moveLine(m)}</li>)}</ul>}
        {!c.plan.ok && <p>Mend the plan first. Prices only mean something against a plan that fits.</p>}
        {reopen && <><h3>What would change this call</h3><p>{reopen}</p></>}
        <div className="buttons">
          {!early && !lock && price?.ok && <button onClick={() => setLock("promise")}>Promise it this quarter</button>}
          {!lock && !w.mustBy && inPlan && <button onClick={() => setLock("out")}>Take it out</button>}
          {lock === "promise" && <button onClick={() => setLock(null)}>Release the promise</button>}
          {lock === "out" && <button onClick={() => setLock(null)}>Put it back</button>}
        </div>
      </div>
      <div>
        <h3>Weeks it takes</h3>
        <p>{Object.entries(w.weeks).filter(([, n]) => n > 0).map(([t, n]) => `${t} ${num(n)}`).join(", ")}{w.quarters === 2 && ", split over two quarters"}.
          {w.cashOnce > 0 && ` ${money(w.cashOnce)} cash once.`}{w.cashYear > 0 && ` ${money(w.cashYear)} cash a year.`}
          {w.fixes && ` Removes ${num(w.removes)}% of "${w.fixes}".`}</p>
        {!pilot && <div className="fields">
          <label><span>Claimed value a year, $</span>
            <NumberField label="Claimed value a year, $" value={w.claim} min={0} max={1e9} onChange={(n) => edit(`"${w.name}" is now claimed at ${money(n)} a year.`, { claim: n })} /></label>
          <label><span>The claim is</span>
            <select value={w.evidence} onChange={(e) => edit(`The claim for "${w.name}" is now ${e.target.value === "finance" ? "measured by finance" : "an estimate"}.`, { evidence: e.target.value as Evidence })}>
              <option value="estimate">an estimate</option><option value="finance">measured by finance</option>
            </select></label>
        </div>}
      </div>
      {pilot && <PilotForm pilot={pilot} w={w} state={state} change={change} />}
    </div>
  );
}

const FIELDS: [keyof Arm, string][] = [["files", "Cases"], ["minutes", "Average minutes"], ["sd", "Spread of minutes (standard deviation)"], ["errors", "Cases with a mistake"]];

function PilotForm({ pilot, w, state, change }: { pilot: Pilot; w: Work; state: State; change: Change }) {
  const j = judgePilot(pilot);
  const put = (text: string, next: Partial<Pilot>) =>
    change(text, { ...state, data: { ...state.data, pilots: state.data.pilots.map((p) => (p === pilot ? { ...p, ...next } : p)) } });
  const cell = (arm: "without" | "withTool", f: keyof Arm, label: string) => {
    const name = `${label} ${arm === "without" ? "without" : "with"} the tool`;
    return (
      <NumberField label={name} value={pilot[arm][f]} whole={f === "files" || f === "errors"}
        min={f === "files" ? Math.max(1, pilot[arm].errors) : 0} max={f === "errors" ? pilot[arm].files : 100000}
        onChange={(n) => put(`${name}: ${num(pilot[arm][f])} became ${num(n)}.`, { [arm]: { ...pilot[arm], [f]: n } })} />
    );
  };
  const money1: ["casesYear" | "dollarsHour" | "costError" | "costCase", string, number][] = [
    ["casesYear", "Cases a year", 1e8], ["dollarsHour", "Cost of a staff hour, $", 10000], ["costError", "Cost of one mistake, $", 1e7], ["costCase", "Tool cost per case, $", 1e5]];
  const lo = Math.min(j.low, 0), hi = Math.max(j.high, 0), span = hi - lo || 1, at = (n: number) => ((n - lo) / span) * 100;
  return (
    <div className="pilot">
      <h3>What the pilot measured</h3>
      <p className="small">Change a number, then press Enter or leave the field. The call is made again. A case is one file, one call or one code change.</p>
      <div className="scroll"><table>
        <thead><tr><th></th><th>Without the tool</th><th>With the tool</th></tr></thead>
        <tbody>{FIELDS.map(([f, label]) => <tr key={f}><th>{label}</th><td>{cell("without", f, label)}</td><td>{cell("withTool", f, label)}</td></tr>)}</tbody>
      </table></div>
      <div className="fields">{money1.map(([k, label, max]) => (
        <label key={k}><span>{label}</span><NumberField label={label} value={pilot[k]} min={k === "casesYear" ? 1 : 0} max={max}
          onChange={(n) => put(`${label}: ${num(pilot[k])} became ${num(n)}.`, { [k]: n })} /></label>
      ))}</div>
      <h3>What that proves</h3>
      <svg viewBox="0 0 100 9" preserveAspectRatio="none" role="img" aria-label={`Saving per case from ${perFile(j.low)} to ${perFile(j.high)}`}>
        <rect x={at(j.low)} y="2" width={Math.max(0.6, at(j.high) - at(j.low))} height="5" className={j.low > 0 ? "good" : "unsure"} />
        <rect x={at(0) - (at(0) > 99 ? 0.4 : 0)} y="0" width="0.4" height="9" className="zero" />
      </svg>
      <p>
        Saved per case, after mistakes and tool cost: <b>{perFile(j.perCase)}</b> on average, somewhere from {perFile(j.low)} to {perFile(j.high)}. The dark line is zero.{" "}
        {j.tooFew ? "With fewer than 30 cases on a side nothing is counted." : j.low > 0
          ? `Only the low end counts: ${perFile(j.low)} × ${pilot.casesYear.toLocaleString("en-US")} cases = ${money(j.counted)} a year, against a claim of ${money(w.claim)}.`
          : "The low end is not above zero, so nothing is counted."}
      </p>
      <p className="small">The range leaves a 1 in 20 chance that the true saving is below its low end. Saved time counts at the cost of a staff hour. It becomes cash only if those hours go to other work or are no longer paid.</p>
    </div>
  );
}
