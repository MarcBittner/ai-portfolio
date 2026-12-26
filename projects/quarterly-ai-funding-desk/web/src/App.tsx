import { useCallback, useEffect, useRef, useState } from "react";
import { BriefPanel } from "./BriefPanel";
import { Decisions } from "./Decisions";
import { NumberField } from "./NumberField";
import { OwnNumbers } from "./OwnNumbers";
import { Answer, NoFit, Since } from "./Answer";
import { getBrief, getPlan, getSample, Refused } from "./api";
import type { Agenda, Brief, Desk, Plan } from "./types";
import { amount, endIncident, INCIDENT_DAYS, list, putIn, record, setRoom, short, startIncident, steps, usd } from "./view";

const KEY = "funding-desk-1";
const fresh = async (): Promise<Desk> => ({ agenda: await getSample(), recorded: null, incident: 0 });
const kept = (): Desk | null => {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; }
};
const keep = (d: Desk) => { try { localStorage.setItem(KEY, JSON.stringify(d)); } catch { /* private window: lives until reload */ } };

// On a phone the result of a press is often off the screen, so bring it into view once it is drawn.
const bring = (id: string, block: ScrollLogicalPosition = "nearest") =>
  setTimeout(() => document.getElementById(id)?.scrollIntoView({ block, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }), 50);

export type Change = (f: (d: Desk) => Desk) => Promise<boolean>;

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const [brief, setBrief] = useState<Brief | null>(null);
  const [writing, setWriting] = useState(false);
  const [open, setOpen] = useState("");
  const [own, setOwn] = useState(false);
  const current = useRef<Desk | null>(null);
  const planned = useRef<Plan | null>(null);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  const show = useCallback(async (d: Desk) => {
    const p = await getPlan(d);
    if (p.status === "no_fit" && planned.current?.status === "ok") bring("answer");
    current.current = d;
    planned.current = p;
    keep(d);
    setDesk(d);
    setPlan(p);
    setBrief(null);
    setProblems([]);
  }, []);

  // One at a time, each on top of the one before: two quick presses cannot overwrite each other.
  const enqueue = useCallback((job: () => Promise<void>): Promise<boolean> => {
    const run = queue.current.then(job).then(() => true, (e) => {
      bring("problems");
      setProblems(e instanceof Refused ? e.problems : ["Something went wrong. Reset sample data starts again."]);
      return false;
    });
    queue.current = run;
    return run;
  }, []);

  const change: Change = useCallback((f) => enqueue(async () => { if (current.current) await show(f(current.current)); }), [enqueue, show]);

  const press = (f: (d: Desk) => Desk, result: string) => void change(f).then((done) => { if (done) bring(result); });

  const start = useCallback(() => enqueue(async () => {
    const saved = kept();
    if (saved) {
      try { return await show(saved); } catch (e) {
        if (!(e instanceof Refused) || /did not answer|could not answer/.test(e.message)) throw e;
      }
    }
    await show(await fresh());
  }), [enqueue, show]);
  useEffect(() => { void start(); }, [start]);

  const reset = () => enqueue(async () => { await show(await fresh()); setOpen(""); setOwn(false); });
  const writeBrief = () => {
    const asked = current.current;
    if (writing || !asked) return;
    setWriting(true);
    // Not in the queue: a slow model must not hold up the other buttons. A brief for a plan that has changed is dropped.
    getBrief(asked).then((b) => {
      if (current.current !== asked) { bring("problems"); return setProblems(["The plan changed while the brief was being written. Press the button again for the new plan."]); }
      setBrief(b);
      setProblems([]);
      bring("brief", "start");
    }, (e) => {
      setProblems(e instanceof Refused ? e.problems : ["The brief could not be written. Try again in a moment."]);
      bring("problems");
    }).finally(() => setWriting(false));
  };

  const complaint = problems.length > 0 && (
    <div className="panel bad" id="problems" role="alert">
      <h2>{plan ? "That did not go through" : "The desk is not ready"}</h2>
      <ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul>
      {plan ? <button onClick={() => setProblems([])}>Close this message</button> : <button onClick={() => void start()}>Try again</button>}
    </div>
  );

  const name = (id: string) => desk?.agenda.asks.find((a) => a.id === id)?.name ?? id;
  const ok = plan?.status === "ok";
  return (
    <main>
      <header>
        <div>
          <h1>Quarterly AI funding desk</h1>
          <p className="lead">For whoever runs the AI steering committee. Every sponsor brings a benefit claim, and they all need the
            same few security reviewers and engineers. See what stands up, what to fund, and who has to wait.</p>
        </div>
        <div className="row">
          <button onClick={() => setOwn((x) => !x)} aria-expanded={own}>Use your own numbers</button>
          <button onClick={() => void reset()}>Reset sample data</button>
        </div>
      </header>
      {!plan && !complaint && <p className="panel">Working out the plan.</p>}
      {complaint}
      {desk && plan && <>
        {own && <OwnNumbers desk={desk} change={change} done={() => { setOwn(false); setOpen(""); }} />}
        {ok ? <Answer plan={plan} name={name} change={change} choices={desk.agenda.force.length + desk.agenda.out.length} />
          : <NoFit plan={plan} name={name} change={change} choices={desk.agenda.force.length + desk.agenda.out.length} />}
        <div className="row path">
          <button className="main" disabled={!ok} onClick={() => press((d) => (planned.current?.status === "ok" ? record(d, planned.current) : d), "since")}>
            {desk.recorded ? "1. Record this decision again" : "1. Record this decision"}</button>
          {desk.incident
            ? <button className="main" onClick={() => press(endIncident, desk.recorded ? "since" : "answer")}>Give the {desk.incident} days back</button>
            : <button className="main" disabled={!desk.agenda.capacity.security} onClick={() => press(startIncident, desk.recorded ? "since" : "answer")}>
              2. An incident takes {Math.min(INCIDENT_DAYS, desk.agenda.capacity.security)} security days</button>}
          <button className="main" disabled={!ok || writing} onClick={writeBrief}>{writing ? "Writing the brief" : "3. Write the committee brief"}</button>
        </div>
        {plan.since && <Since plan={plan} name={name} keep={(ids) => press((d) => putIn(d, ids), "since")} choices={desk.agenda.force.length + desk.agenda.out.length} />}
        <div className="two">
          <Claims plan={plan} />
          <Teams plan={plan} agenda={desk.agenda} name={name} change={change} />
        </div>
        <Decisions plan={plan} agenda={desk.agenda} open={open} setOpen={setOpen} name={name} change={change} overrule={(f) => press(f, "answer")} />
        <Counting plan={plan} agenda={desk.agenda} change={change} />
        {brief && <BriefPanel brief={brief} />}
      </>}
      <footer>The operator, its people and its figures are invented. The server does not store your changes. This browser keeps them.</footer>
    </main>
  );
}

function Claims({ plan }: { plan: Plan }) {
  const rows = steps(plan);
  const most = Math.max(1, ...rows.map((r) => r.left + r.width));
  return (
    <section className="panel">
      <h2>From what is claimed to what stands up</h2>
      <ol className="fall">
        {rows.map((r) => (
          <li key={r.label} className={r.total ? "total" : ""} title={`${r.label}: ${usd(r.value)}`}>
            <span className="what">{r.label}<small>{r.note}</small></span>
            <span className="track"><i style={{ left: `${(Math.max(0, r.left) / most) * 100}%`, width: `${(r.width / most) * 100}%` }} /></span>
            <b>{short(r.value)}</b>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Teams({ plan, agenda, name, change }: { plan: Plan; agenda: Agenda; name: (id: string) => string; change: Change }) {
  return (
    <section className="panel">
      <h2>What the shared teams can carry</h2>
      <p>Change what a team has this quarter and the plan is worked out again.</p>
      {plan.resources.map((r) => (
        <div className="team" key={r.resource}>
          <div className="row between">
            <b>{r.label}</b>
            <NumberField label={`${r.label} available`} hide unit={r.resource === "funds" ? "$" : "days"} value={agenda.capacity[r.resource]}
              save={(n) => change((d) => setRoom(d, r.resource, n))} />
          </div>
          <span className="track"><i className={r.used > r.room ? "over" : ""} style={{ width: `${r.room ? Math.min(100, (r.used / r.room) * 100) : r.used ? 100 : 0}%` }} /></span>
          <small>{plan.status === "ok" ? "Plan uses" : "Required work needs"} {r.resource === "funds" ? usd(r.used) : r.used} of {amount(r.resource, r.room)}.
            All asks together want {amount(r.resource, r.asked)}.
            {r.next_extra !== null && <> <strong>{amount(r.resource, r.next_extra)} more would bring in {list(r.next_in.map(name))}
              {r.next_out.length > 0 && <> in place of {list(r.next_out.map(name))}</>}: {usd(r.next_gain)} in the first year.</strong></>}
          </small>
        </div>
      ))}
    </section>
  );
}

function Counting({ plan, agenda, change }: { plan: Plan; agenda: Agenda; change: Change }) {
  const set = (k: keyof Agenda["policy"]) => (n: number) =>
    change((d) => ({ ...d, agenda: { ...d.agenda, policy: { ...d.agenda.policy, [k]: n } } }));
  const same = plan.same_plan_for_estimate;
  return (
    <section className="panel">
      <h2>How much a claim counts</h2>
      <p>These are your finance team's call, not facts. A result measured against a baseline counts in full.</p>
      <div className="fields">
        <NumberField label="Measured, but no baseline" unit="%" value={agenda.policy.no_baseline} save={set("no_baseline")} />
        <NumberField label="Estimate only" unit="%" value={agenda.policy.estimate} save={set("estimate")} />
        <NumberField label="Freed time with no cash lever" unit="%" value={agenda.policy.freed_time} save={set("freed_time")} />
      </div>
      {same && <p>{same[0] === same[1]
        ? <>The plan changes as soon as you move the weight of an estimate from {same[0]}%, tried in steps of 5. Settle that number first.</>
        : <>The plan stays the same with the weight of an estimate anywhere from {same[0]}% to {same[1]}%, tried in steps of 5.</>}</p>}
    </section>
  );
}
