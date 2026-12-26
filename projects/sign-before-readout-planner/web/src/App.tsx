import { Fragment, useDeferredValue, useEffect, useMemo, useState } from "react";
import { Detail } from "./Detail";
import { OwnData } from "./OwnData";
import { Axis, Track, scaleOf } from "./Timeline";
import { faults, mondayOf, slip, type Choice, type Inputs } from "./model";
import { solve, type Row } from "./plan";
import { sample } from "./sample";
import { load, save } from "./store";
import { changes, date, day, decision, hired, note, percent, seatVerdict, short, weeks, whyChoice } from "./words";

const monday = mondayOf(new Date());
interface WhatIf { slip: number; chance: number | null; seat: boolean }
const NONE: WhatIf = { slip: 0, chance: null, seat: false };
const apply = (x: Inputs, w: WhatIf): Inputs => ({
  ...x, dates: slip(x.dates, w.slip), chance: w.chance ?? x.chance, seats: x.seats + (w.seat ? 1 : 0),
});

const groups = (past: boolean): { title: string; hint: string; has: Row["choice"][] }[] => [
  { title: "Sign before the trial result", hint: "Money at risk", has: ["sign", "exit"] },
  { title: past ? "Needed because the trial succeeded" : "Do not sign before the trial result", hint: past ? "" : "No contract money at risk", has: ["wait", "after"] },
  { title: "Needed whatever the result", hint: "Also if the trial fails", has: ["regardless"] },
];

export function App() {
  const [plan0, setPlan] = useState(() => load(monday));
  const [whatIf, setWhatIf] = useState(NONE);
  const [open, setOpen] = useState<string | null>(null);
  const [showNote, setShowNote] = useState(false);
  const [copied, setCopied] = useState("");
  const [own, setOwn] = useState(0);
  useEffect(() => save(plan0, monday), [plan0]);

  const live = useMemo(() => apply(plan0, whatIf), [plan0, whatIf]);
  const x = useDeferredValue(live);
  const agreed = useMemo(() => solve(plan0, monday), [plan0]);
  const plan = useMemo(() => solve(x, monday), [x]);
  const other = useMemo(() => {
    const seats = whatIf.seat ? x.seats - 1 : x.seats + 1;
    return seats >= 1 && seats <= 3 ? solve({ ...x, seats }, monday) : null;
  }, [x, whatIf.seat]);
  const scale = scaleOf(plan, x, monday);
  const touched = whatIf.slip !== 0 || whatIf.seat || (whatIf.chance !== null && whatIf.chance !== plan0.chance);
  const moved = touched ? changes(agreed, plan, monday) : [];

  const early = plan.rows.filter((r) => r.choice === "sign" || r.choice === "exit").sort((a, b) => a.sign - b.sign);
  const soon = plan.rows.filter((r) => r.choose <= 4).sort((a, b) => a.choose - b.choose);
  const late = plan.rows.filter((r) => r.late > 0);
  const seat = !other ? null : whatIf.seat ? hired(other.cost - plan.cost, x.seatPrice) : seatVerdict(plan.cost - other.cost, x.seatPrice);
  const past = plan.readout === 0;

  const use = (next: Inputs): string[] => {
    const bad = faults(next, monday);
    if (!bad.length) { setPlan(next); setOwn((n) => n + 1); }
    return bad;
  };
  const force = (name: string, c: Choice | null) => {
    const { [name]: _, ...rest } = plan0.forced;
    setPlan({ ...plan0, forced: c ? { ...rest, [name]: c } : rest });
  };
  const reset = () => { setPlan(sample(monday)); setWhatIf(NONE); setOpen(null); setShowNote(false); setOwn((n) => n + 1); };
  const keep = () => { setPlan(live); setWhatIf(NONE); setOwn((n) => n + 1); };
  const text = showNote ? note(x, plan, monday, seat) : "";
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied("Copied."); } catch { setCopied("The browser blocked copying. Select the text instead."); }
  };

  return (
    <main>
      <header>
        <h1>Which IT contracts to sign before the trial result</h1>
        <p className="lead">
          For the head of IT at a drug company with one late-stage trial. Each system takes months to choose, build and validate.
          Sign too early, and the money is lost if the trial fails. Sign too late, and the launch waits.
        </p>
        <p className="lead">This plan is for an invented company. <b>Press a system</b> to see the sums behind its date, or a <b>What if</b> button to see what moves.</p>
      </header>

      <section className="verdict" aria-live="polite">
        <div>
          <span className="big">{past ? "The trial result is in" : early.length ? `Sign ${early.length} contract${early.length === 1 ? "" : "s"} before the result` : "Sign nothing before the result"}</span>
          <span>{past ? "This plan assumes that the trial succeeded." : `The result is due ${date(x.dates.readout)}, with a ${percent(x.chance)} chance of success.`}</span>
        </div>
        {!past && <div><span className="big">{short(plan.lossIfFail)}</span><span>lost on these contracts if the trial fails</span></div>}
        <div>
          <span className="big">{soon.length ? `Start choosing ${soon.length} now` : "Start nothing yet"}</span>
          <span>{soon.length ? `Within four weeks: ${soon.map((r) => r.name).join(", ")}.` : `The first one starts ${day(monday, Math.min(...plan.rows.map((r) => r.choose)))}.`}</span>
        </div>
        {late.length > 0 && <div className="bad"><span className="big">⚠ {late.length} late</span><span>{late.map((r) => `${r.name}: ${weeks(r.late)}`).join(", ")}</span></div>}
      </section>

      <section className="whatif" aria-label="What if">
        <h2>What if</h2>
        <div className="buttons">
          <button aria-pressed={whatIf.slip === 12} onClick={() => setWhatIf({ ...whatIf, slip: whatIf.slip === 12 ? 0 : 12 })}>The trial runs 12 weeks late</button>
          <button aria-pressed={whatIf.slip === -8} onClick={() => setWhatIf({ ...whatIf, slip: whatIf.slip === -8 ? 0 : -8 })}>The result comes 8 weeks early</button>
          <button aria-pressed={whatIf.seat} disabled={plan0.seats >= 3} onClick={() => setWhatIf({ ...whatIf, seat: !whatIf.seat })}>We hire one more validation lead</button>
          {!past && <label className="slider">Chance of success <b>{percent(live.chance)}</b>
            <input type="range" min={5} max={95} step={5} value={Math.round(live.chance * 100)} onChange={(e) => setWhatIf({ ...whatIf, chance: Number(e.target.value) / 100 })} />
          </label>}
        </div>
        {touched && (
          <div className="moved" aria-live="polite">
            <h3>{moved.length ? `${moved.length} of ${plan.rows.length} systems change` : "No system changes"}</h3>
            {moved.length > 0 && <ul>{moved.map((m) => <li key={m.name}><b>{m.name}:</b> {m.text}</li>)}</ul>}
            {whatIf.slip !== 0 && <p>The first SOX control tests follow the fiscal year, so that date stays.</p>}
            <div className="buttons">
              <button className="main" onClick={keep}>Make this the plan</button>
              <button onClick={() => setWhatIf(NONE)}>Back to the agreed plan</button>
            </div>
          </div>
        )}
        {seat && <p className="seat">{!whatIf.seat && <b>One more validation lead? </b>}{seat} This counts them as free to start this week.</p>}
      </section>

      <section className="plan">
        <div className="planhead">
          <h2>The plan</h2>
          <ul className="legend">
            <li><i className="choose" />Choose vendor</li><li><i className="diamond" />Sign</li><li><i className="build" />Build</li>
            <li><i className="validate" />Validate</li><li><i className="train" />Train</li><li><i className="line" />Trial result</li>
          </ul>
        </div>
        <div className="row axisrow"><span className="hint">Press a system to see the sums.</span><Axis x={x} scale={scale} monday={monday} /></div>
        {groups(past).map((g) => {
          const rows = plan.rows.filter((r) => g.has.includes(r.choice)).sort((a, b) => a.sign - b.sign);
          return rows.length > 0 && (
            <Fragment key={g.title}>
              <h3 className="group">{g.title} <small>{g.hint}</small></h3>
              {rows.map((r) => {
                const s = x.systems.find((y) => y.name === r.name)!;
                const isOpen = open === r.name;
                return (
                  <div key={r.name} className={`item ${isOpen ? "open" : ""}`}>
                    <button className="row" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : r.name)}>
                      <span className="about">
                        <span className="name">{r.name}{r.late > 0 && <em>⚠ {weeks(r.late)} late</em>}</span>
                        <span className="do"><b>{decision(r, past)}</b> · sign by {day(monday, r.sign)}{r.lossIfFail > 0 && <> · {short(r.lossIfFail)} at risk</>}</span>
                        <span className="why">{whyChoice(r, s, x, past)}</span>
                      </span>
                      <Track r={r} s={s} scale={scale} monday={monday} readout={plan.readout} />
                    </button>
                    {isOpen && <Detail r={r} s={s} x={x} plan={plan} monday={monday} onForce={(c) => force(r.name, c)}
                      onSave={(next) => use({ ...plan0, systems: plan0.systems.map((y) => (y.name === s.name ? next : y)) })} />}
                  </div>
                );
              })}
            </Fragment>
          );
        })}
        <div className="row leads">
          <span className="about"><span className="name">Validation {x.seats === 1 ? "lead" : "leads"}</span>
            <span className="why">{x.seats === 1 ? "One person" : `${x.seats} people`} can validate {x.seats === 1 ? "one system" : `${x.seats} systems`} at a time. A full stretch here pushes other systems to start sooner.</span></span>
          <span className="track">
            <span className="result" style={{ left: scale.at(plan.readout) }} />
            {plan.rows.map((r) => {
              const len = x.systems.find((s) => s.name === r.name)!.validate;
              return len > 0 && <span key={r.name} className="bar validate" title={`${r.name}: ${day(monday, r.validate)}, ${weeks(len)}`}
                style={{ left: scale.at(r.validate), width: `calc(${scale.at(r.validate + len)} - ${scale.at(r.validate)} - 1px)`, opacity: x.seats > 1 ? 0.65 : 1 }} />;
            })}
          </span>
        </div>
        <p className="foot">
          {past ? `Going live late costs ${short(plan.cost)} in this plan.`
            : `The average cost of this plan is ${short(plan.cost)}: what is lost on contracts if the trial fails, exit clauses, and the cost of going live late, each weighted by its chance.`}
          {plan.complete ? " Each order in which the systems could be validated was compared or ruled out as dearer." : " The list is long, so not each validation order was tried. A cheaper plan may exist."}
        </p>
      </section>

      <section>
        <div className="buttons">
          <button className="main" onClick={() => { setShowNote(!showNote); setCopied(""); }}>{showNote ? "Close the note" : "Write the note for the CFO"}</button>
          <button onClick={reset}>Reset sample data</button>
        </div>
        {showNote && <div className="note"><pre>{text}</pre><div className="buttons"><button onClick={copy}>Copy the note</button><span role="status">{copied}</span></div></div>}
      </section>

      <section>
        <details>
          <summary><h2>Use your own dates and systems</h2></summary>
          <OwnData key={own} x={plan0} monday={monday} onUse={(next) => { use(next); setWhatIf(NONE); setOpen(null); window.scrollTo({ top: 0 }); }} />
        </details>
        <p className="foot">The company, systems and prices are invented. The plan is worked out in your browser and stays there. No AI model is used.</p>
      </section>
    </main>
  );
}
