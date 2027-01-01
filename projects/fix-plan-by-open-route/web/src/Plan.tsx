import { useEffect, useRef, useState } from "react";
import type { Change } from "./App";
import type { Model } from "./engine/graph";
import type { World } from "./engine/parse";
import { greedy, many, showDay, teamsOf, type MoreHours, type Pin, type Pins, type Plan, type Planned } from "./engine/plan";
import { addHours } from "./labels";
import { MAX_HOURS, replan } from "./state";

interface Props { world: World; model: Model; plan: Plan; more: MoreHours[]; second: number; pins: Pins; change: Change }

export function PlanView({ world, model, plan, more, second, pins, change }: Props) {
  const total = Object.values(Object.assign({}, ...world.stores.map((s) => s.customers)) as Record<string, number>).reduce((a, b) => a + b, 0);
  const setHours = (team: string, h: number) => change((s) => replan(s, { hours: { ...s.hours, [team]: Math.min(MAX_HOURS, Math.max(0, h)) } }));
  const setPin = (id: string, pin: string) => change((s) => {
    const next = { ...s.pins };
    if (pin) next[id] = pin as Pin; else delete next[id];
    return replan(s, { pins: next });
  });
  const score = greedy(world, model, plan.hours, "score"), due = greedy(world, model, plan.hours, "due");
  const bars: [string, number, string][] = [
    ["Today", plan.before.customers, "no work done"],
    ["Hours spent by scanner score", score.customers, score.tickets.join(", ") || "no ticket fits"],
    ["Hours spent by due date", due.customers, due.tickets.join(", ") || "no ticket fits"],
    ["This plan", plan.after.customers, plan.chosen.map((t) => t.id).join(", ") || "no ticket fits"],
  ];
  const groups: [string, string, Planned[]][] = [
    ["Do this week", "", plan.tickets.filter((t) => t.group === "do")],
    ["Due by Friday, but waits: needs your signed exception", "An auditor will ask for it. The reason below goes into the brief.", plan.exceptions],
    ["Can wait, not due this week", "", plan.tickets.filter((t) => t.group === "wait")],
  ];
  return (
    <>
      <section className="answer">
        <div>
          <h2>{plan.chosen.length ? `Do these ${many(plan.chosen.length, "ticket")} in the week of ${showDay(plan.monday)}` : `No ticket is planned for the week of ${showDay(plan.monday)}`}</h2>
          <p className="big"><b>{plan.before.customers}</b><span aria-hidden="true"> → </span><span className="sr"> down to </span><b className={plan.after.customers ? "bad" : "good"}>{plan.after.customers}</b> <span>of {total} customers could have their data reached from the internet</span></p>
          {plan.problem && <p className="alert" role="alert">{plan.problem}</p>}
          <p>{plan.after.routes.length
            ? <>Still open: {plan.after.stores.join(", ")}, through {[...new Set(plan.after.routes.map((r) => r.door))].join(", ")}. <a href="#routes">See the routes</a></>
            : <>All {many(plan.before.routes.length, "route")} found in the files are cut. <a href="#routes">See the routes</a></>}</p>
          {second === plan.after.customers
            ? <p className="small">Counted twice: the search ran again on a copy of the files with this work done, and also found {second}.</p>
            : <p className="alert">A second search, on a copy of the files with this work done, found {second} customers and not {plan.after.customers}. One of the tickets opens something while it closes something else, for example by removing a policy that also denies access. Trust {second} and look at the detach-policy tickets.</p>}
          <p>Next: change the hours below and see what the plan gives up. Then <a href="#check">check whether finished work is really finished</a>.</p>
          {!plan.exact && <p className="small">Too many tickets touch a route to try every choice. This plan was built step by step, so a better one may exist.</p>}
        </div>
        <div className="bars" role="img" aria-label={bars.map(([n, c]) => `${n}: ${c} customers`).join(". ")}>
          <h3>Customers within reach, same hours spent three ways</h3>
          {bars.map(([name, n, tickets]) => (
            <div key={name} className="bar">
              <span>{name}</span><b>{n}</b>
              <i><svg viewBox="0 0 100 4" preserveAspectRatio="none" aria-hidden="true"><rect width="100" height="4" className="track" /><rect width={total ? (100 * n) / total : 0} height="4" className={name === "This plan" ? "mine" : "other"} /></svg></i>
              <small>{tickets}</small>
            </div>
          ))}
        </div>
      </section>

      <section className="hours">
        <div>
          <h3>Hours you have this week</h3>
          <div className="teams">{teamsOf(world).map((team) => <HourField key={team} team={team} hours={plan.hours[team] ?? 0} used={plan.used[team] ?? 0} set={(h) => setHours(team, h)} />)}</div>
          <Changed plan={plan} />
        </div>
        <div>
          <h3>What more hours would buy</h3>
          {more.length ? <ul className="more">{more.map((x) => (
            <li key={x.team}>
              <button onClick={() => setHours(x.team, (plan.hours[x.team] ?? 0) + x.extra)}>{addHours(x.extra, x.team)}</button>
              <span>{plan.after.customers} → <b>{x.customers}</b> customers, {many(x.exceptions, "exception")} to sign instead of {plan.exceptions.length}</span>
            </li>))}</ul>
            : <p>{plan.problem ? "First solve the must-do tickets." : !plan.exact ? "Not worked out with this many tickets." : plan.after.customers === 0 ? "Nothing. No customer is within reach any more." : "Up to 40 more hours for one team alone would not bring the number down. No open ticket cuts what is left, or two teams are needed."}</p>}
        </div>
      </section>

      {groups.map(([title, hint, list]) => (
        <section key={title}>
          <h3>{title} <span className="count">{list.length}</span></h3>
          {hint && list.length > 0 && <p className="small">{hint}</p>}
          {list.length === 0 ? <p className="small">None.</p> : (
            <div className="scroll">
              <table className="tickets">
                <thead><tr><th>Ticket</th><th>Why</th><th>Team</th><th>Hours</th><th>Score</th><th>Due</th><th>Your call</th></tr></thead>
                <tbody>{list.map((t) => (
                  <tr key={t.id}>
                    <td className="name"><b>{t.id}</b> {t.title}</td>
                    <td className="why">{t.reason}</td>
                    <td data-label="Team">{t.team}<small>{t.owner}</small></td>
                    <td data-label="Hours">{t.hours}</td>
                    <td data-label="Score">{t.score.toFixed(1)}</td>
                    <td data-label="Due" className={t.late ? "late" : ""}>{showDay(t.due)}{t.late && <small>late</small>}</td>
                    <td data-label="Your call"><select aria-label={`Your call on ${t.id}`} value={pins[t.id] ?? ""} onChange={(e) => setPin(t.id, e.target.value)}>
                      <option value="">Plan decides</option><option value="must">Must do</option><option value="hold">Not this week</option>
                    </select></td>
                  </tr>))}</tbody>
              </table>
            </div>)}
        </section>
      ))}
      <NotJudged world={world} />
    </>
  );
}

function HourField({ team, hours, used, set }: { team: string; hours: number; used: number; set: (h: number) => void }) {
  const [text, setText] = useState(String(hours));
  useEffect(() => setText(String(hours)), [hours]);
  const n = text.trim() === "" ? NaN : Number(text);
  const wrong = !Number.isFinite(n) || n < 0 || n > MAX_HOURS;
  return (
    <div className="team">
      <label htmlFor={`h-${team}`}>{team}</label>
      <div>
        <button aria-label={`One ${team} hour less`} onClick={() => set(hours - 1)}>−</button>
        <input id={`h-${team}`} inputMode="decimal" value={text} aria-invalid={wrong} onBlur={() => wrong && setText(String(hours))}
          onChange={(e) => { const v = e.target.value.slice(0, 6); setText(v); const x = Number(v); if (v.trim() && Number.isFinite(x) && x >= 0 && x <= MAX_HOURS) set(x); }} />
        <button aria-label={`One ${team} hour more`} onClick={() => set(hours + 1)}>+</button>
      </div>
      <small className={wrong ? "late" : ""}>{wrong ? `A number from 0 to ${MAX_HOURS}` : `${used} of ${hours} used`}</small>
    </div>
  );
}

/** Says what the last input did to the plan. */
function Changed({ plan }: { plan: Plan }) {
  const last = useRef<{ plan: Plan; note: string }>({ plan, note: "" });
  if (last.current.plan !== plan) {
    const old = last.current.plan;
    const gone = old.chosen.filter((t) => !plan.chosen.some((x) => x.id === t.id)).map((t) => t.id);
    const come = plan.chosen.filter((t) => !old.chosen.some((x) => x.id === t.id)).map((t) => t.id);
    const moved = [come.length ? `In: ${come.join(", ")}.` : "", gone.length ? `Out: ${gone.join(", ")}.` : ""].filter(Boolean).join(" ");
    last.current = { plan, note: `Your last change: ${moved || "the same tickets."} Customers within reach ${old.after.customers} → ${plan.after.customers}. Exceptions ${old.exceptions.length} → ${plan.exceptions.length}.` };
  }
  return <p className="changed" role="status">{last.current.note || "Change a number and the plan is worked out again."}</p>;
}

export function NotJudged({ world }: { world: World }) {
  if (!world.notes.length) return null;
  return <section className="notes"><h3>Not judged <span className="count">{world.notes.length}</span></h3><ul>{world.notes.slice(0, 50).map((n) => <li key={n}>{n}</li>)}</ul></section>;
}
