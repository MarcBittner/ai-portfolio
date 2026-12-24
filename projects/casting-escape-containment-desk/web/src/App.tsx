import { useMemo, useState } from "react";
import { BladeMap } from "./BladeMap";
import { BladePanel } from "./BladePanel";
import { logCheck, recordResults, release, reportDefect } from "./core/actions";
import { analyze, count, heatHold, listedSteps } from "./core/engine";
import { makePlan } from "./core/plan";
import { byCustomer, containmentRecord, pct, some, stillNeeded, verdictOn } from "./core/record";
import { STEP_NAME, type Settings } from "./core/types";
import { DataPanel } from "./DataPanel";
import { NumberField } from "./NumberField";
import { money, once, PlanPanel } from "./PlanPanel";
import { fit, useDesk } from "./store";

export function App() {
  const { now, error, act, undo, reset, canUndo } = useDesk();
  const { ds, set } = now;
  const [selected, setSelected] = useState<string | null>(null);
  const [causeKey, setCauseKey] = useState<string | null>(null);
  const [resets, setResets] = useState(0);
  const [panel, setPanel] = useState<"data" | "record" | null>(null);

  const a = useMemo(() => analyze(ds, set), [ds, set]);
  const plan = useMemo(() => makePlan(ds, set, set.hours), [ds, set]);
  const today = useMemo(() => makePlan(ds, set, 0), [ds, set]);
  const open = ds.orders.filter((o) => !o.released);
  const defects = a.blades.filter((b) => b.status === "defect");
  const blade = a.blades.find((b) => b.serial === selected);
  const cause = a.causes.find((c) => c.key === causeKey) ?? null;
  const notices = byCustomer(a);
  const heat = heatHold(a);
  const freeOf = (part: string) => a.blades.filter((b) => b.status === "free" && b.part === part).length;
  const modes = [...new Set(ds.causes.map((c) => c.mode))];
  const missed = a.stations.filter((s) => s.misses.length > 0);
  const record = panel === "record" ? containmentRecord(ds, set, a) : "";

  const change = (s: Partial<Settings>, field?: string) => act((d) => ({ ds: d.ds, set: fit(d.ds, { ...d.set, ...s }) }), field);
  const go = (id: string) => document.getElementById(id)?.scrollIntoView({ block: "start" });
  const spend = (s: Settings, blades: number) => ({ ...s, hours: Math.max(0, +(s.hours - blades * s.hoursPerBlade).toFixed(2)) });
  const inspect = (accepted: string[], rejected: string[]) => act((d) => {
    let next = d.ds;
    if (accepted.length) next = recordResults(next, d.set, accepted, d.set.station, "accept");
    if (rejected.length) next = recordResults(next, d.set, rejected, d.set.station, "reject");
    return { ds: next, set: spend(d.set, accepted.length + rejected.length) };
  });
  const download = () => {
    const url = URL.createObjectURL(new Blob([record], { type: "text/plain" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: "containment-record.txt" });
    link.click();
    URL.revokeObjectURL(url);
  };

  const other = a.stations.filter((s) => s.qualified && s.inService).sort((x, y) => y.bound - x.bound)[0];
  const gain = plan.orders.length > today.orders.length || plan.notifyAfter >= count(a, "notify")
    ? `${plan.orders.length} of ${open.length} open orders can leave` : `blades on customer notices fall from ${count(a, "notify")} to ${plan.notifyAfter}`;
  const next = open.length > 0 && plan.refused ? other
    ? { say: `${plan.refused} Choose ${other.station} instead.`, press: "Go to the hours", run: () => go("plan") }
    : { say: `${plan.refused} No other station can now.`, press: "Go to the stations", run: () => go("stations") }
    : plan.blades.length > 0 ? {
      say: `Inspect ${some(plan.blades.length, "blade")} on ${set.station}. If ${plan.blades.length === 1 ? "it passes" : "all pass"}, ${gain}.`,
      press: plan.blades.length === 1 ? "See the blade" : `See the ${plan.blades.length} blades`, run: () => go("plan"),
    } : today.orders.length > 0 ? { say: `Release ${today.orders.join(", ")}.`, press: "Go to the orders", run: () => go("orders") }
      : open.length > 0 ? { say: "No plan within these hours frees another order. Change the hours or the station.", press: "Go to the hours", run: () => go("plan") }
        : { say: notices.length ? "Send the customer notices and save the record." : "Save the record.", press: "Open the record", run: () => setPanel("record") };

  return (
    <main key={resets}>
      <header className="row between">
        <div>
          <h1>Casting escape containment desk</h1>
          <p className="soft">For the head of quality at a foundry. A customer found a defect that your X-ray passed: what to hold, whom to tell, what can still ship.</p>
        </div>
        <div className="row">
          <button className="quiet" disabled={!canUndo} onClick={undo}>Undo</button>
          <button className="quiet" onClick={() => setPanel(panel === "data" ? null : "data")}>Your data</button>
          <button className="quiet" onClick={() => setPanel(panel === "record" ? null : "record")}>Containment record</button>
          <button className="quiet" onClick={() => { reset(); setSelected(null); setCauseKey(null); setPanel(null); setResets(resets + 1); }}>Reset sample data</button>
        </div>
      </header>
      {error && <p role="alert" className="alert">{error}</p>}

      <section className="verdict">
        <p className="lead">
          {defects.length === 0 ? "No blade has this defect on record." : defects.length === 1
            ? <>Blade {defects[0].serial} {defects[0].reported ? "came back from the customer" : "was rejected"} with {set.mode.toLowerCase()}.</>
            : <>{defects.length} blades have {set.mode.toLowerCase()}: {defects.slice(0, 6).map((b) => b.serial).join(", ")}{defects.length > 6 ? " and more" : ""}.</>}{" "}
          {open.length === 0 ? "Every order is released." : <b>{today.orders.length} of {open.length} open orders can leave now.</b>}
        </p>
        <p className="next row"><span><b>Next:</b> {next.say}</span> <button onClick={next.run}>{next.press}</button></p>
        <div className="piles">
          <div className="pile free"><strong>{count(a, "free")}</strong> free to ship</div>
          <div className="pile hold"><strong>{count(a, "hold")}</strong> hold in house</div>
          <div className="pile notify"><strong>{count(a, "notify")}</strong> already shipped and suspect
            <small>{notices.length ? `Tell ${notices.map(([c, s]) => `${c} (${s.length})`).join(", ")}` : "No customer notice needed"}</small>
          </div>
        </div>
        <ul className="why">
          {missed.map((s) => (
            <li key={s.station}>
              {s.station} passed {s.misses.length === 1 ? `blade ${s.misses[0]}` : `${s.misses.length} of these blades`}. Counting {s.misses.length === 1 ? "that miss" : "those misses"}, it has found{" "}
              {s.hits} of {s.trials} known defects, which shows only {pct(s.bound)} detection. {s.qualified
                ? "That is still enough to clear a suspect blade." : "Below 90%, so its accepts cannot clear a suspect blade."}
            </li>
          ))}
          {a.stations.filter((s) => s.voided > 0).map((s) => (
            <li key={`${s.station} void`}>{s.station} failed a check. {some(s.voided, "accept")} after the last passed check {s.voided === 1 ? "is" : "are"} void.</li>
          ))}
          {heat.heats.length > 0 && heat.missed > 0 && (
            <li>Holding only alloy heat {heat.heats.join(", ")} would miss {some(heat.missed, "suspect blade")} and stop {heat.stoppedForNothing} that are free.</li>
          )}
        </ul>
        <label className="field">Defect found by the lab{" "}
          <select value={set.mode} onChange={(e) => change({ mode: e.target.value })}>{modes.map((m) => <option key={m}>{m}</option>)}</select>
        </label>
      </section>

      {panel === "data" && (
        <DataPanel ds={ds} onClose={() => setPanel(null)} onUse={(d) => {
          if (act((x) => ({ ds: d, set: fit(d, x.set) }))) { setPanel(null); setSelected(null); setCauseKey(null); }
        }} />
      )}
      {panel === "record" && (
        <section className="panel" aria-label="Containment record">
          <div className="row between"><h2>Containment record and customer notices</h2>
            <div className="row"><button onClick={download}>Download</button><button className="quiet" onClick={() => setPanel(null)}>Close</button></div>
          </div>
          <pre>{record}</pre>
        </section>
      )}

      <div className="two">
        <div>
          <BladeMap a={a} selected={selected} cause={cause} planned={new Set(plan.blades)}
            onShowAll={() => setCauseKey(null)} onSelect={(s) => setSelected(s === selected ? null : s)} />
          {blade && (
            <BladePanel blade={blade} ds={ds} station={set.station} mode={set.mode} onClose={() => setSelected(null)}
              onResult={(r) => inspect(r === "accept" ? [blade.serial] : [], r === "reject" ? [blade.serial] : [])}
              onReport={() => act((d) => ({ ...d, ds: reportDefect(d.ds, blade.serial) }))} />
          )}
          <section className="panel" id="stations">
            <h2>Can the inspections be believed?</h2>
            <div className="scroll">
              <table className="cards">
                <thead><tr><th>Station</th><th>Known defects found</th><th>Detection shown at 95% confidence</th><th>Can clear a suspect blade</th><th>Accepts void</th><th>Station check</th></tr></thead>
                <tbody>
                  {a.stations.length === 0 && <tr><td colSpan={6}>No station has a detection study for this defect. Add one to the capability table in Your data.</td></tr>}
                  {a.stations.map((s) => (
                    <tr key={s.station}>
                      <td>{s.station}</td>
                      <td data-label="Known defects found">{s.hits} of {s.trials}{s.misses.length ? ` (${s.misses.length} from this case)` : ""}</td>
                      <td data-label="Detection shown at 95% confidence">{pct(s.bound)}</td>
                      <td data-label="Can clear a suspect blade">{!s.qualified ? "No, needs 90%" : s.inService ? "Yes" : "Not until it passes a check"}</td>
                      <td data-label="Accepts void">{s.voided || "none"}</td>
                      <td className="stack">
                        <button className="quiet" onClick={once(() => act((d) => ({ ...d, ds: logCheck(d.ds, s.station, "fail") })))}>Log failed check</button>
                        <button className="quiet" onClick={once(() => act((d) => ({ ...d, ds: logCheck(d.ds, s.station, "pass") })))}>Log passed check</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="soft">A failed check voids every accept back to the last passed check. A later pass does not bring them back.</p>
          </section>
        </div>
        <div>
          <section className="panel" id="orders">
            <h2>Monday's orders</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>Order</th><th>Part</th><th className="num">Needs</th><th className="num">Free</th><th className="num">If late</th><th /></tr></thead>
                <tbody>
                  {ds.orders.map((o) => (
                    <tr key={o.id}>
                      <td>{o.id}<small>{o.customer}</small></td><td>{o.part}</td><td className="num">{o.qty}</td>
                      <td className="num">{o.released ? "" : freeOf(o.part)}</td><td className="num">{money(o.late_cost)}</td>
                      <td>{o.released ? "Released" : (
                        <button className={today.orders.includes(o.id) ? "" : "quiet"}
                          onClick={once(() => act((d) => ({ ...d, ds: release(d.ds, d.set, o.id) })))}>Release</button>
                      )}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {open.length > 0 && <p className="soft">Orders for the same part share the free blades. Best set to send now: {today.orders.join(", ") || "none"}.</p>}
          </section>
          <PlanPanel ds={ds} set={set} plan={plan} stations={a.stations} openOrders={open.length} onSet={change} onRecord={inspect} />
        </div>
      </div>

      <section className="panel">
        <h2>What could have caused it</h2>
        <div className="row">
          <NumberField label="A bad batch shows the defect in at least 1 blade in" value={set.oneIn} min={1} max={100} whole onChange={(oneIn) => change({ oneIn }, "oneIn")} />
          <NumberField label="Accept a wrong all-clear" unit="% of the time" value={set.wrongCallPct} min={1} max={50} onChange={(wrongCallPct) => change({ wrongCallPct }, "wrongCallPct")} />
        </div>
        <div className="scroll">
          <table className="cards">
            <thead><tr><th>Cause</th><th>Verdict</th><th>Clean blades still needed</th><th>On the map</th><th>Take off by hand</th></tr></thead>
            <tbody>
              {a.causes.map((c) => (
                <tr key={c.key} className={c.cleared || c.byHand ? "off" : ""}>
                  <td>{STEP_NAME[c.step]} {c.value}</td>
                  <td data-label="Verdict">{verdictOn(c, set)}</td>
                  <td data-label="Clean blades still needed">{stillNeeded(c, a.stations.some((s) => s.station === set.station && s.qualified))}</td>
                  <td data-label="On the map"><button className="quiet" aria-pressed={causeKey === c.key} onClick={() => { setCauseKey(causeKey === c.key ? null : c.key); if (causeKey !== c.key) go("map"); }}>
                    {causeKey === c.key ? "Show all" : "Show"}</button></td>
                  <td data-label="Take off by hand"><input type="checkbox" aria-label={`Take ${STEP_NAME[c.step]} off by hand`} checked={c.byHand}
                    onChange={() => change({ removed: c.byHand ? set.removed.filter((s) => s !== c.step) : [...set.removed, c.step] })} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="soft">Steps that can cause {set.mode.toLowerCase()}: {listedSteps(ds, set.mode).map((s) => STEP_NAME[s]).join(", ")}.
          The list is the causes table in Your data.</p>
      </section>

      <footer>All blades, customers and orders are invented. Your work stays in this browser tab.</footer>
    </main>
  );
}
