import { useState } from "react";
import type { State } from "./App";
import { type Outcome, type Plan, SKILLS, stepHours, weekDate } from "./engine";
import { day, firmOf } from "./words";

export function WhatIf({ state, onPlan }: { state: State; onPlan: (plan: Plan) => void }) {
  const { plan } = state;
  const biggest = [...plan.firms].filter((f) => f.closes <= plan.start).sort((a, b) => b.files - a.files)[0] ?? plan.firms[0];
  const [firmId, setFirm] = useState(biggest.id);
  const [stepId, setStep] = useState("mfa");
  const firm = plan.firms.find((f) => f.id === firmId) ?? plan.firms[0];
  const open = plan.steps.filter((s) => !firm.done.includes(s.id) && !firm.failsFirst.includes(s.id));
  const step = open.find((s) => s.id === stepId) ?? open[0];
  const set = (id: string, failsFirst: string[]) => onPlan({ ...plan, firms: plan.firms.map((f) => (f.id === id ? { ...f, failsFirst } : f)) });
  const failing = plan.firms.flatMap((f) => f.failsFirst.map((s) => ({ firm: f, step: plan.steps.find((x) => x.id === s)! })));
  return (
    <section className="panel">
      <h2>What if a rollout fails?</h2>
      <p className="soft">A tax program or a scanner stops signing in, and the change is rolled back. The hours are spent, and the second try starts the week after.</p>
      <div className="row">
        <label>Firm <select value={firm.id} onChange={(e) => setFirm(e.target.value)}>{plan.firms.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}</select></label>
        <label>Step <select value={step?.id ?? ""} onChange={(e) => setStep(e.target.value)} disabled={!step}>{open.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}{!step && <option value="">nothing left to do</option>}</select></label>
        <button className="main" disabled={!step} onClick={() => step && set(firm.id, [...firm.failsFirst, step.id])}>Fail the first try</button>
      </div>
      {failing.map(({ firm: f, step: s }) => (
        <p key={f.id + s.id} className="failing">In the plan: <b>{s.name}</b> fails at <b>{f.name}</b> and takes {stepHours(s, f.staff)} hours a second time. <button onClick={() => set(f.id, f.failsFirst.filter((x) => x !== s.id))}>Take it back</button></p>
      ))}
    </section>
  );
}

export function ThisWeek({ plan, out }: { plan: Plan; out: Outcome }) {
  return (
    <section className="panel">
      <h2>Work for the week of {day(weekDate(plan.start, 0))}</h2>
      {SKILLS.map((name, k) => {
        const jobs = out.firms.flatMap((r) => r.runs.filter((x) => x.weeks[0] && plan.steps.find((s) => s.id === x.step)!.skill === k).map((x) => ({ r, x })));
        return (
          <div key={name}>
            <h3><span className={`key s${k}`}>{name}</span></h3>
            {jobs.length ? <ul>{jobs.map(({ r, x }) => <li key={r.id + x.step}>{firmOf(plan, r.id).name}: {plan.steps.find((s) => s.id === x.step)!.name}, {x.weeks[0]} hours{x.last === 0 ? "" : ", goes on later"}</li>)}</ul> : <p className="soft">Nothing can be done this week.</p>}
          </div>
        );
      })}
    </section>
  );
}
