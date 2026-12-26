import { useEffect, useMemo, useState } from "react";
import { DataPanel } from "./DataPanel";
import { check, inputs, type Rules, type Run, type Vehicle } from "./engine/model";
import { build, countRun, withRun, type TableKey } from "./engine/parse";
import { allPlans, edges, findPlan, look, reasons, schedule, testFirst, type Plan, type Reason } from "./engine/plan";
import { read, sample, write, type Saved } from "./state";
import { dayNo, days, edgeLines, failWords, foundText, list, names, nf, note, pct, REQ, share, signed, testText, togetherText, verdict } from "./words";

export function App() {
  const [saved, setSaved] = useState<Saved>(read);
  const [searched, setSearched] = useState(false);
  const [version, setVersion] = useState(0);
  useEffect(() => write(saved), [saved]);

  // Tables and rules are checked before they get into `saved`, so this always builds.
  const v = useMemo(() => build(saved.tables, saved.rules).vehicle!, [saved.tables, saved.rules]);
  const ids = useMemo(() => v.fixes.map((_, i) => i).filter((i) => saved.picked.includes(v.fixes[i].fix)), [v, saved.picked]);
  const plans = useMemo(() => allPlans(v), [v]);
  const found = useMemo(() => findPlan(plans), [plans]);
  const now = useMemo(() => look(v, ids), [v, ids]);
  const why = useMemo(() => reasons(v, now), [v, now]);
  const tests = useMemo(() => (now.closes && now.inTime ? testFirst(v, plans, now) : []), [v, plans, now]);
  const limits = useMemo(() => (now.closes ? edges(v, now) : []), [v, now]);

  const pick = (list: number[]) => setSaved((s) => ({ ...s, picked: list.map((i) => v.fixes[i].fix) }));
  const isFound = found.plan.ids.join() === ids.join();
  const say = verdict(now, v.rules);

  const setTable = (k: TableKey, csv: string) => {
    const tables = { ...saved.tables, [k]: csv };
    const r = build(tables, saved.rules);
    if (r.vehicle) setSaved({ ...saved, tables });
    return r.vehicle ? [] : (r.errors[k] ?? Object.values(r.errors).flat());
  };
  const setRule = (k: keyof Rules, x: number) => {
    const rules = { ...saved.rules, [k]: x };
    const r = build(saved.tables, rules);
    if (r.vehicle) setSaved({ ...saved, rules });
    return r.vehicle ? "" : Object.values(r.errors).flat()[0];
  };

  return (
    <main>
      <header>
        <p className="kicker">Vehicle margin fix desk · invented water-propelled spacecraft</p>
        <button className="quiet" onClick={() => { setSaved(sample()); setSearched(false); setVersion((n) => n + 1); }}>Reset sample data</button>
      </header>
      <h1>It ships in {dayNo(v.rules.shipDays)} working {v.rules.shipDays === 1 ? "day" : "days"}. Which fixes go in?</h1>
      <p className="lead">For the engineer who signs off the whole spacecraft. Each lead asks for a fix that is right for their own part, and each fix moves somebody else's margin. This desk tries each combination on the whole vehicle, the crews and the one test stand.</p>
      <div className="actions">
        <button onClick={() => { pick(found.plan.ids); setSearched(true); }}>Find the set that closes</button>
        <button className="quiet" onClick={() => { pick(v.fixes.map((_, i) => i)); setSearched(false); }}>Take every ask</button>
        <button className="quiet" onClick={() => { pick([]); setSearched(false); }}>Take none</button>
      </div>

      <p aria-live="polite" className={`verdict ${say.good ? "good" : "bad"}`}><b>{say.good ? "Go" : "No go"}</b> {say.text}</p>
      <section>
        {searched && isFound && <p className="found">{foundText(found, plans, v.rules)}</p>}
        <Margins plan={now} rules={v.rules} />
        {now.closes && <p className="hint after">{togetherText(now.reqs)} The {v.rules.bar}% bar is for each limit alone.</p>}
      </section>

      <section>
        <h2>What each lead asks for</h2>
        <p className="hint">Tick a fix to put it in. Delta-v, gas time, heat and launch mass show how far it moves each margin, against the set that is ticked now. Red means it takes margin away.</p>
        <Asks v={v} now={now} why={why} toggle={(i) => { setSearched(false); pick(ids.includes(i) ? ids.filter((x) => x !== i) : [...ids, i].sort((a, b) => a - b)); }} />
      </section>

      {now.closes && now.inTime && (
        <section>
          <h2>Test before you cut metal?</h2>
          {tests.length ? tests.map((t) => (
            <div className="test" key={t.test.test}>
              <p><b>{t.test.test}</b> first. It takes {days(t.test.days)}{t.saves >= 0.05 ? ` and saves ${nf(t.saves, 1)} days on average, after its own time` : " and about pays for itself"}.</p>
              <div className="odds" role="img" aria-label={testText(t, now)}>
                <i className="a" style={{ flexGrow: t.odds.small }} /><i className="b" style={{ flexGrow: t.odds.full }} /><i className="c" style={{ flexGrow: t.odds.neither }} />
              </div>
              <ul className="legend">
                <li><i className="a" />{share(t.odds.small)}: {names(t.small.fixes)} is enough. Ready on day {dayNo(t.test.days + t.small.finish)}.</li>
                <li><i className="b" />{share(t.odds.full)}: {names(now.fixes)} is still the set. Ready on day {dayNo(t.latest)}.</li>
                <li><i className="c" />{share(t.odds.neither)}: neither set closes, and you know it before metal is cut.</li>
              </ul>
            </div>
          )) : <p>None of the tests listed is likely to spare enough work to pay for its own days and still make the ship date.</p>}
        </section>
      )}

      {now.ids.length > 0 && <Timeline v={v} now={now} />}

      <section>
        <h2>What would change this answer</h2>
        <LeftOut v={v} now={now} count={(run) => setTable("runs", countRun(saved.tables.runs, run))} />
        <AddRun runs={v.runs} add={(r) => setTable("runs", withRun(saved.tables.runs, r))} done={() => { setSearched(false); setVersion((n) => n + 1); }} />
        {now.closes ? (
          <>
            <p>The set stops closing when one of these moves alone, with the rest as it is:</p>
            <ul className="edges">{limits.flatMap(edgeLines).map((l) => <li key={l}>{l}.</li>)}</ul>
          </>
        ) : <p>The limits of each measured number show here once the ticked set closes.</p>}
      </section>

      <NotePanel text={note(v, now, tests, limits)} />
      <DataPanel key={version} saved={saved} setTable={setTable} setRule={setRule} />
      <Method />
    </main>
  );
}

function Margins({ plan, rules }: { plan: Plan; rules: Rules }) {
  const late = plan.finish - rules.shipDays;
  return (
    <div className="scroll">
      <table className="margins">
        <thead><tr><th>Must hold</th><th className="n">Now</th><th className="n">Limit</th><th className="n">Margin</th><th>Chance it holds, bar at {rules.bar}%</th></tr></thead>
        <tbody>
          {plan.reqs.map((r) => {
            const q = REQ[r.key];
            return (
              <tr key={r.key} className={r.ok ? "" : "fails"}>
                <th>{q.name}</th>
                <td className="n">{nf(r.value, q.digits)} {q.unit}</td>
                <td className="n">{r.key === "dv" ? "at least" : "at most"} {nf(r.need, q.digits)}</td>
                <td className="n">{signed(r.margin, q.digits)}</td>
                <td><span className="chance"><span className="track"><i style={{ width: `${r.chance * 100}%` }} /><u style={{ left: `${rules.bar}%` }} /></span><b>{pct(r.chance)}</b> {r.ok ? "holds" : "too low"}</span></td>
              </tr>
            );
          })}
          <tr className={late > 0 ? "fails" : ""}>
            <th>Ship date</th><td className="n">day {dayNo(plan.finish)}</td><td className="n">at most {dayNo(rules.shipDays)}</td><td className="n">{signed(-late, Number.isInteger(late) ? 0 : 1)}</td>
            <td>{late > 0 ? <><b>{days(late)} late</b></> : plan.ids.length ? "fixes, stand and close-out done in time" : "no work added"}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function reasonText(r: Reason): string {
  if (r.inPlan) {
    if (r.breaks.length) return `Keep. Without it: ${failWords(r.breaks)}.`;
    return r.days < 0 ? `Could go. Without it nothing new falls below the bar, and it is ${days(-r.days)} sooner.` : "Could go. Without it nothing new falls below the bar.";
  }
  const time = r.days > 0 ? `adds ${days(r.days)}` : "adds no days";
  const cures = r.cures.length ? `Cures ${list(r.cures.map((q) => REQ[q.key].short.toLowerCase()))}. ` : "";
  return cures + (r.breaks.length ? `Breaks ${failWords(r.breaks)}, ${time}.` : `Breaks nothing, ${time}.`);
}

function Asks({ v, now, why, toggle }: { v: Vehicle; now: Plan; why: Reason[]; toggle: (i: number) => void }) {
  return (
    <div className="scroll">
      <table className="asks">
        <thead><tr><th>Fix and who asks</th><th className="n">Build + stand</th>{now.reqs.map((r) => <th className="n" key={r.key}>{REQ[r.key].short}, {REQ[r.key].unit}</th>)}<th>For the vehicle</th></tr></thead>
        <tbody>
          {v.fixes.map((f, i) => {
            const on = now.ids.includes(i);
            const other = check(v, (on ? now.ids.filter((x) => x !== i) : [...now.ids, i].sort((a, b) => a - b)).map((x) => v.fixes[x]));
            return (
              <tr key={f.fix} className={on ? "on" : ""}>
                <th><label><input type="checkbox" checked={on} onChange={() => toggle(i)} /><span>{f.fix}<small>{f.lead} lead, {f.team} crew</small></span></label></th>
                <td className="n" data-l="Build + stand">{dayNo(f.build)} + {dayNo(f.stand)} days</td>
                {now.reqs.map((r, k) => {
                  const d = (on ? r.margin - other[k].margin : other[k].margin - r.margin);
                  const t = signed(d, REQ[r.key].digits);
                  return <td key={r.key} data-l={REQ[r.key].short} className={`n ${t === "0" ? "zero" : d < 0 ? "minus" : "plus"}`}>{t}</td>;
                })}
                <td className="why">{reasonText(why[i])}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {!v.fixes.length && <p>No fixes are listed. Add some under "Your data and rules".</p>}
    </div>
  );
}

function Timeline({ v, now }: { v: Vehicle; now: Plan }) {
  const s = useMemo(() => schedule(now.fixes, v.rules.closeout), [v, now]);
  const span = Math.max(s.finish, v.rules.shipDays, 1);
  const at = (from: number, to: number) => ({ left: `${(from / span) * 100}%`, width: `${((to - from) / span) * 100}%` });
  return (
    <section>
      <h2>Crews and the one test stand</h2>
      <p className="hint">Order that finishes soonest. A crew builds one fix at a time, and the stand takes one fix at a time.</p>
      <div className="gantt">
        {s.slots.map((x) => (
          <div className="row" key={x.fix}>
            <span>{x.fix}</span>
            <div className="lane">
              <i className="build" style={at(x.buildFrom, x.buildTo)} title={`Build, day ${x.buildFrom} to ${x.buildTo}`} />
              <i className="stand" style={at(x.standFrom, x.standTo)} title={`Test stand, day ${x.standFrom} to ${x.standTo}`} />
              <u style={{ left: `${(v.rules.shipDays / span) * 100}%` }} />
            </div>
            <small>built day {dayNo(x.buildTo)}{x.standTo > x.standFrom ? `, stand day ${dayNo(x.standFrom)} to ${dayNo(x.standTo)}` : ""}</small>
          </div>
        ))}
      </div>
      <p className="legend inline"><span><i className="build" />Build</span><span><i className="stand" />Test stand</span><span><i className="ship" />Ship date</span><span>Close-out of {days(v.rules.closeout)} follows the last fix.</span></p>
    </section>
  );
}

function LeftOut({ v, now, count }: { v: Vehicle; now: Plan; count: (run: string) => void }) {
  const out = v.runs.filter((r) => !r.counted);
  if (!out.length) return <p>Each hot-fire run in the table is counted.</p>;
  const all = check(v, now.fixes, { ...inputs(v), isp: inputs(v, true).isp });
  return (
    <div className="ask">
      <p><b>{out.length === 1 ? `Run ${out[0].run} is left out of the Isp.` : `${out.length} hot-fire runs are left out of the Isp.`}</b> {out.length === 1 && out[0].note ? `${out[0].note}. ` : ""}
        With {out.length === 1 ? "it" : "them"} counted, the chance on delta-v goes from {pct(now.reqs[0].chance)} to {pct(all[0].chance)}.</p>
      {out.map((r) => <button className="quiet" key={r.run} onClick={() => count(r.run)}>Count {r.run}</button>)}
    </div>
  );
}

function AddRun({ runs, add, done }: { runs: Run[]; add: (run: Record<string, string>) => string[]; done: () => void }) {
  const [thrust, setThrust] = useState("3.93");
  const [flow, setFlow] = useState("1.262");
  const [msg, setMsg] = useState("");
  const [added, setAdded] = useState("");
  const last = runs[runs.length - 1];
  const isp = Number(thrust) / (Number(flow) / 1000) / 9.80665;
  let k = runs.length + 1;
  while (runs.some((r) => r.run === `HF-${String(k).padStart(2, "0")}`)) k++;
  return (
    <form className="ask" onSubmit={(e) => {
      e.preventDefault();
      const run = `HF-${String(k).padStart(2, "0")}`;
      // A double press must not count one firing twice.
      if (last.run === added && last.thrust === Number(thrust) && last.flow === Number(flow)) { setMsg(`${added} already has these numbers. Change them to add another run.`); return; }
      const errors = /[,\t"\n]/.test(thrust + flow) ? ["Use a point for decimals, and no commas."]
        : add({ run, thrust_n: thrust.trim(), flow_g_s: flow.trim(), counted: "yes", note: "Added on this page" });
      setMsg(errors[0]?.replace(/^Line \d+: /, "").replace("thrust_n", "Thrust").replace("flow_g_s", "Flow") ?? "");
      if (!errors.length) { setAdded(run); done(); }
    }}>
      <p><b>The next hot-fire comes in.</b> {Number.isFinite(isp) && isp > 0 ? `These numbers give an Isp of ${nf(isp, 1)} s.` : ""}</p>
      <label>Thrust, N <input inputMode="decimal" value={thrust} maxLength={12} onChange={(e) => setThrust(e.target.value)} /></label>
      <label>Flow, g/s <input inputMode="decimal" value={flow} maxLength={12} onChange={(e) => setFlow(e.target.value)} /></label>
      <button className="quiet">Add this run</button>
      {!msg && last.run === added && <p className="added" role="status">{added} is counted. It is the last line of the hot-fire table, where you can take it out.</p>}
      {msg && <p className="error" role="alert">{msg}</p>}
    </form>
  );
}

function NotePanel({ text }: { text: string }) {
  const [state, setState] = useState("");
  useEffect(() => setState(""), [text]);
  return (
    <section>
      <h2>Decision note</h2>
      <pre>{text}</pre>
      <button className="quiet" onClick={() => {
        if (!navigator.clipboard) { setState("This browser does not let the page copy. Select the text above."); return; }
        navigator.clipboard.writeText(text).then(() => setState("Copied."), () => setState("This browser does not let the page copy. Select the text above."));
      }}>Copy note</button> <span role="status">{state}</span>
    </section>
  );
}

function Method() {
  return (
    <section>
      <details>
        <summary>How the numbers are worked out</summary>
        <ul>
          <li>Delta-v = Isp × 9.80665 × ln(launch mass ÷ mass at the end). Water that leaks counts as still on board through each burn, which is the worst case.</li>
          <li>Time to gas = water × kWh per kg ÷ power. Heat = power × (1 − 4.41 ÷ kWh per kg), as 4.41 kWh per kg is what splitting water stores.</li>
          <li>Isp and kWh per kg are the mean of the counted runs. Their spread is run scatter over the root of the number of runs, joined with the meter error. More runs shrink only the first part.</li>
          <li>Parts grow by how they are known: weighed 0%, drawn 4%, guess 12%, with one sigma of 0.5%, 2% and 6%.</li>
          <li>The chance is the margin over its spread on a normal curve, one condition at a time. The figure for all four at once takes the four misses off 100%. That is the least it can be, however the four are linked.</li>
        </ul>
      </details>
    </section>
  );
}
