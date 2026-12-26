import { useState } from "react";
import { addDays, daysBetween, say } from "./dates.ts";
import { lowest } from "./forecast.ts";
import { checkCost, heldFee, judge, look } from "./plan.ts";
import type { Outcome } from "./plan.ts";
import { CRAFTS } from "./types.ts";
import type { Expected, Job, Part, Plan, Studio, Way } from "./types.ts";
import { forecastText, money, one, overall, rate, verdictText, weakest } from "./words.ts";

interface Props {
  s: Studio;
  plan: Plan;
  o: Outcome;
  /** The outcome before the plan, or null when the week is shown as it stands. */
  before: Outcome | null;
  expected: Expected;
  onPlan: (p: Plan) => void;
  onExpected: (part: string, rounds: number | null) => void;
}

function Timeline({ s, job, o, before, weeks }: { s: Studio; job: Job; o: Outcome; before: Outcome | null; weeks: number }) {
  const at = (d: string) => (100 * daysBetween(s.monday, d)) / (weeks * 7);
  const clip = (x: number) => Math.min(100, Math.max(0, x));
  const launch = o.runs[job.name].launch;
  const old = before?.runs[job.name].launch;
  const promised = clip(at(job.promised));
  const end = launch ? clip(at(launch)) : 100;
  const late = !launch || launch > job.promised;
  const label = `Promised ${say(job.promised)}. ${launch ? `Forecast ${say(launch)}` : "No forecast date"}.`;
  return (
    <div className="line" role="img" aria-label={label}>
      <div className="track" style={{ backgroundSize: `${100 / weeks}% 100%` }}>
        <i className="work" style={{ width: `${Math.min(end, promised)}%` }} />
        {late && <i className={launch ? "over" : "over open"} style={{ left: `${promised}%`, width: `${end - promised}%` }} />}
        {old && old !== launch && at(old) <= 100 && <i className="old" style={{ left: `${at(old)}%` }} title={`Before the plan: ${say(old)}`} />}
        <i className="flag" style={{ left: `${promised}%` }} />
        {launch && at(launch) <= 100 && <i className={late ? "end late" : "end"} style={{ left: `${end}%` }} />}
      </div>
      <div className="dates">
        <span>Promised <b>{say(job.promised)}</b>{job.fixed ? ", fixed" : ""}</span>
        <span className={late ? "late" : ""}>Forecast <b>{launch ? say(launch) : "none"}</b></span>
      </div>
    </div>
  );
}

function PartRow({ s, job, part, plan, expected, onPlan, onExpected }: { job: Job; part: Part } & Omit<Props, "o" | "before">) {
  const f = look(job, part, expected);
  const last = part.rounds.at(-1);
  const way = plan.ways[part.key];
  const choose = (value: string) => {
    const { [part.key]: _, ...ways } = plan.ways;
    onPlan({ ...plan, ways: value ? { ...ways, [part.key]: value as Way } : ways });
  };
  return (
    <tr className={f.stuck && !way ? "stuck" : ""}>
      <th scope="row">{part.name}</th>
      <td data-label="Last tests" className="num">{part.rounds.length ? part.rounds.slice(-3).map((r) => `${rate(r.passed, r.cases)}%`).join("  ") : "not tested"}</td>
      <td data-label="Bar" className="num">{part.bar}%</td>
      <td data-label="Rounds to go" className={f.stuck ? "late" : ""}>{forecastText(f)}</td>
      <td data-label="How sure">{last ? <>{last.cases} cases: could be as low as {Math.floor(lowest(last.passed, last.cases))}%</> : "none yet"}</td>
      <td data-label="For this launch">
        <select aria-label={`What to do with ${part.name}`} value={way ?? ""} onChange={(e) => choose(e.target.value)}>
          <option value="">{f.why === "met" ? "In the launch" : "Keep working on it"}</option>
          {part.ways.includes("hold") && <option value="hold">Launch without it ({money(heldFee(job, part))})</option>}
          {part.ways.includes("check") && <option value="check">Checked by a person ({money(checkCost(s, part))})</option>}
        </select>
      </td>
      <td data-label="Rounds you expect">
        <select aria-label={`Rounds you expect for ${part.name}`} disabled={f.why === "met"} value={expected[part.key] ?? ""}
          onChange={(e) => onExpected(part.key, e.target.value ? Number(e.target.value) : null)}>
          <option value="">Use the forecast</option>
          {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => <option key={n} value={n}>{n} more</option>)}
        </select>
      </td>
    </tr>
  );
}

function Detail({ job, ...p }: { job: Job } & Omit<Props, "before">) {
  const all = overall(job);
  const stuck = job.parts.filter((x) => look(job, x, p.expected).stuck);
  const lowBar = Math.min(...job.parts.map((x) => x.bar));
  const run = p.o.runs[job.name];
  const waits = run.waited.map((w, c) => ({ w, c })).filter((x) => x.w >= 0.05);
  return (
    <div className="detail">
      {stuck.length > 0 && all !== null && all >= lowBar && (
        <p><b>Taken together, {all}% of its test cases pass.</b> An average like that is how a stuck part gets reported green. The bar holds for each part, so read them one by one.</p>
      )}
      <div className="scroll">
        <table>
          <thead><tr><th>Part</th><th>Last tests</th><th>Bar</th><th>Rounds to go</th><th>How sure is that rate</th><th>For this launch</th><th>Rounds you expect</th></tr></thead>
          <tbody>{job.parts.map((part) => <PartRow key={part.key} part={part} job={job} {...p} />)}</tbody>
        </table>
      </div>
      <p>
        One round takes {job.roundDays} working days and {CRAFTS.map((c, i) => ({ c, d: job.need[i] })).filter((x) => x.d > 0)
          .map((x) => `${one(x.d)} ${x.c.toLowerCase()}`).join(", ")} (days of work). Then {job.prepDays} days of preparation
        and {job.approvalDays} of client approval.
        {waits.length > 0 && <> Under this order it loses {waits.map((x) => `${one(x.w)} weeks to ${CRAFTS[x.c].toLowerCase()}`).join(" and ")}.</>}
        {" "}{job.lateCost ? `A late week costs ${money(job.lateCost)}.` : "A late week is not priced."}
      </p>
    </div>
  );
}

export function Board(p: Props) {
  const { s, plan, o, before, expected } = p;
  const [open, setOpen] = useState<string | null>(null);
  const jobs = plan.order.map((n) => s.jobs.find((j) => j.name === n)!);
  const ends = jobs.flatMap((j) => [j.promised, o.runs[j.name].launch, before?.runs[j.name].launch]).filter((d): d is string => !!d);
  const weeks = Math.min(20, Math.max(8, ...ends.map((d) => Math.ceil((daysBetween(s.monday, d) + 1) / 7))));
  const move = (i: number, by: number) => {
    const order = [...plan.order];
    [order[i], order[i + by]] = [order[i + by], order[i]];
    p.onPlan({ ...plan, order });
  };
  return (
    <section>
      <div className="bar">
        <h2>Signed launches, in the order they get people</h2>
        <p className="key"><i className="flag" /> promised <i className="end" /> forecast {before && <><i className="old" /> before the plan</>}</p>
      </div>
      <ol className="board">
        <li className="head" aria-hidden="true">
          <span>People</span><span>Launch</span><span>Producer says</span><span>Furthest from its bar</span>
          <span className="weeks">{Array.from({ length: Math.ceil(weeks / 2) }, (_, i) => <i key={i}>{say(addDays(s.monday, i * 14))}</i>)}</span>
          <span>What the tests and the crew say</span>
        </li>
        {jobs.map((j, i) => {
          const v = judge(s, plan, o, j.name, expected);
          const w = weakest(j, plan, expected);
          const last = w?.rounds.at(-1);
          const held = j.parts.filter((x) => plan.ways[x.key]);
          const isOpen = open === j.name;
          return (
            <li key={j.name} className={v.kind === "holds" ? "job" : "job bad"}>
              <div className="row">
                <div className="order">
                  <b>{i + 1}</b>
                  <button aria-label={`Move ${j.name} up`} disabled={!i} onClick={() => move(i, -1)}>↑</button>
                  <button aria-label={`Move ${j.name} down`} disabled={i === jobs.length - 1} onClick={() => move(i, 1)}>↓</button>
                </div>
                <button className="name" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : j.name)}>
                  <b>{j.name}</b><span>{j.work}</span><em>{isOpen ? "Close" : "See why"}</em>
                </button>
                <span className="says"><small>Producer says </small><i className={`dot ${j.says}`} />{j.says}</span>
                <div className="part">
                  {w && last ? (
                    <>
                      <span>{w.name}</span>
                      <div className="meter" role="img" aria-label={`${rate(last.passed, last.cases)}% pass, ${w.bar}% needed`}>
                        <i style={{ width: `${(100 * last.passed) / last.cases}%` }} className={look(j, w, expected).stuck ? "stuck" : ""} /><u style={{ left: `${w.bar}%` }} />
                      </div>
                      <small>{rate(last.passed, last.cases)}% pass, needs {w.bar}%</small>
                    </>
                  ) : <span>{w ? `${w.name}: not tested yet` : "All at their bar"}</span>}
                  {held.map((x) => <small key={x.key} className="treated">{x.name}: {plan.ways[x.key] === "hold" ? "held for later" : "checked by a person"}</small>)}
                </div>
                <Timeline s={s} job={j} o={o} before={before} weeks={weeks} />
                <p className="verdict">{verdictText(j, v, o)}</p>
              </div>
              {isOpen && <Detail job={j} {...p} />}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
