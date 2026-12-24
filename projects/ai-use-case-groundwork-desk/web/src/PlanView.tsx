import { Fragment, useState } from "react";
import type { Choice, Plan, Row, Slot, Use, Workbook } from "./types";
import { lanes, money, nameOf } from "./view";

interface Props {
  wb: Workbook; plan: Plan; uses: Record<Use, string>; change: (next: Workbook) => Promise<boolean>; open: (agreement: string) => void;
}
const BADGE: Record<Row["verdict"], string> = {
  promise: "Promise", displaced: "Not this time", blocked: "Agreement forbids it", too_late: "Not in time",
  too_big: "Too big for the team", no_people: "Nobody to do it", out: "Ruled out",
};
const KIND: Record<Slot["kind"], string> = {
  groundwork: "Data groundwork", build: "Building a use case", review: "Clinician review", wait: "Waiting for a signature",
};
const weeks = (n: number) => `${n} week${n === 1 ? "" : "s"}`;

function NumberBox({ label, value, min, max, set }: { label: string; value: number | null; min: number; max: number; set: (n: number | null) => void }) {
  const [text, setText] = useState(value === null ? "" : String(value));
  const commit = () => {
    const n = text.trim() === "" ? null : Number(text);
    if (n !== null && (!Number.isInteger(n) || n < min || n > max)) setText(value === null ? "" : String(value));
    else if (n !== value) set(n);
  };
  return (
    <label>{label}
      <input inputMode="numeric" value={text} onChange={(e) => setText(e.target.value)} onBlur={commit}
        onKeyDown={(e) => { if (e.key === "Enter") commit(); }} />
    </label>
  );
}

export default function PlanView({ wb, plan, uses, change, open }: Props) {
  const [picked, setPicked] = useState("");
  const [hover, setHover] = useState<Slot | null>(null);
  const promised = plan.requests.filter((r) => r.verdict === "promise");
  const fragile = promised.filter((r) => !r.firm);
  const { horizon, overrun_percent: overrun, cautious } = wb.settings;
  const biggest = plan.requests.find((r) => r.id === plan.baseline.first[0]);
  const settings = (s: Partial<Workbook["settings"]>) => void change({ ...wb, settings: { ...wb.settings, ...s } });
  const people = (role: string, by: number) =>
    void change({ ...wb, team: wb.team.map((t) => (t.role === role ? { ...t, people: t.people + by } : t)) });
  const edit = (id: string, patch: Partial<Workbook["requests"][number]>) =>
    void change({ ...wb, requests: wb.requests.map((r) => (r.id === id ? { ...r, ...patch } : r)) });
  const keep = (id: string, on: boolean) =>
    void change({ ...wb, groundwork: wb.groundwork.map((g) => (g.id === id ? { ...g, keep: on } : g)) });
  const effect = (x: { drops: string[]; slips: { id: string; weeks: number }[] }) =>
    [...x.drops.map((d) => `${nameOf(wb, d)} drops out`), ...x.slips.map((s) => `${nameOf(wb, s.id)} is ${weeks(s.weeks)} later`)].join(", ");
  const blocker = biggest?.verdict === "blocked" ? wb.agreements.find((a) => a.unread
    && wb.requests.find((r) => r.id === biggest.id)?.data.some((d) => d.agreement === a.id)) : undefined;
  const monday = plan.schedule.filter((s) => s.start === 0 && s.role);
  const end = Math.max(horizon, ...plan.schedule.map((s) => s.end));

  return (
    <>
      <section className="verdict">
        <h2>Promise {promised.length} of {plan.requests.length} requests by week {horizon}. Worth {money(plan.value)} by year end.</h2>
        <p>Starting with the biggest request first would finish {plan.baseline.finished.length}, worth {money(plan.baseline.value)}.
          {fragile.length > 0 && ` ${fragile.length} of these promises ${fragile.length === 1 ? "misses its" : "miss their"} date if work runs ${overrun}% over.`}</p>
        {biggest && biggest.verdict !== "promise" && (
          <p><strong>{nameOf(wb, biggest.id)}</strong> is the biggest request, and it is not in the plan. {biggest.why}
            {blocker && <> A new version of that agreement has arrived and nobody has read it.{" "}
              <button onClick={() => open(blocker.id)}>Open the new version</button></>}</p>
        )}
        {plan.pin_conflict && <p role="alert">{plan.pin_conflict}</p>}
        {!plan.pin_conflict && plan.advice_value > plan.value && (
          <p>Your own choices cost {money(plan.advice_value - plan.value)} by year end against the desk's advice.</p>
        )}
        {!plan.complete && <p>This many requests give too many orders to try them all. This is the best plan found so far.</p>}
      </section>

      <section className="controls" aria-label="Team and rules">
        {wb.team.map((t) => {
          const l = plan.load.find((x) => x.role === t.role);
          return (
            <div key={t.role} className="step">
              <span>{t.role}<small>{l && l.available ? `${l.used} of ${l.available} weeks booked` : "nobody"}</small></span>
              <button className="quiet" aria-label={`One ${t.role} fewer`} disabled={t.people === 0} onClick={() => people(t.role, -1)}>-</button>
              <b>{t.people}</b>
              <button className="quiet" aria-label={`One ${t.role} more`} disabled={t.people >= 12} onClick={() => people(t.role, 1)}>+</button>
            </div>
          );
        })}
        <NumberBox key={horizon} label="Weeks to plan" value={horizon} min={4} max={52} set={(n) => n && settings({ horizon: n })} />
        <label className="check"><input type="checkbox" checked={cautious} onChange={(e) => settings({ cautious: e.target.checked })} />
          Promise only what survives a {overrun}% overrun</label>
      </section>

      <section className="panel">
        <h2>The requests</h2>
        <div className="scroll"><table>
          <thead><tr><th>Request</th><th className="num">Value a month</th><th>Answer</th><th>Why</th><th /></tr></thead>
          <tbody>{wb.requests.map((r) => {
            const row = plan.requests.find((x) => x.id === r.id)!;
            const on = picked === r.id;
            return (
              <Fragment key={r.id}>
                <tr className={on ? "on" : ""}>
                  <td><strong>{r.name}</strong><small>{r.sponsor}</small></td>
                  <td className="num">{money(r.monthly_value)}{r.contract_value > 0 && <small>+ {money(r.contract_value)} contract</small>}</td>
                  <td><span className={`badge ${row.verdict} ${row.firm ? "firm" : ""}`}>
                    {row.verdict === "promise" ? `Week ${row.finish}` : BADGE[row.verdict]}</span>
                    {row.verdict === "promise" && <small>{row.firm ? `holds at +${overrun}%` : `week ${row.late_finish} at +${overrun}%`}</small>}
                    {r.choice === "pin" && <small>promised by you</small>}</td>
                  <td className="why">{row.why}{row.cost !== null && ` Net cost: ${money(row.cost)}.`}</td>
                  <td><button className="quiet" aria-expanded={on} aria-label={`${on ? "Close" : "What it takes"}: ${r.name}`}
                    onClick={() => setPicked(on ? "" : r.id)}>{on ? "Close" : "What it takes"}</button></td>
                </tr>
                {on && <tr className="detail"><td colSpan={5}>{detail()}</td></tr>}
              </Fragment>
            );

            function detail() {
              const choose = (choice: Choice) => edit(r.id, { choice });
              return (
                <div className="cols">
                  <div>
                    <h3>Everything it rests on</h3>
                    <ol>{row.jobs.map((j) => {
                      const s = plan.schedule.find((x) => x.key === j.key);
                      return <li key={j.key}>{j.name}: {j.role && `${j.role}, `}{weeks(j.weeks)}
                        <span className="soft">{s ? `, weeks ${s.start + 1} to ${s.end}` : ", not scheduled"}</span></li>;
                    })}</ol>
                    <p className="soft">With unlimited people it could be ready in week {row.earliest}. It is needed by week {row.deadline}.</p>
                  </div>
                  <div>
                    <h3>What the agreements say</h3>
                    {r.data.length === 0 && <p>It uses no data under an agreement.</p>}
                    <ul>{r.data.map((d) => {
                      const a = wb.agreements.find((x) => x.id === d.agreement)!;
                      const answer = a.answers[d.use];
                      return <li key={d.agreement + d.use}><strong>{a.name}, {uses[d.use].toLowerCase()}:</strong>{" "}
                        {answer?.clause || "Not mentioned, so an amendment is planned."}{" "}
                        <button className="link" onClick={() => open(a.id)}>Open agreement</button></li>;
                    })}</ul>
                    <h3>Your call</h3>
                    <div className="row">
                      {r.choice !== "pin" && row.verdict !== "blocked" && <button onClick={() => choose("pin")}>Promise it anyway</button>}
                      {r.choice !== "out" && <button className="quiet" onClick={() => choose("out")}>Rule it out</button>}
                      {r.choice !== "auto" && <button className="quiet" onClick={() => choose("auto")}>Back to the desk's advice</button>}
                    </div>
                    <div className="row">
                      <NumberBox key={`v${r.monthly_value}`} label="Value a month ($)" value={r.monthly_value} min={0} max={100000000} set={(n) => edit(r.id, { monthly_value: n ?? 0 })} />
                      <NumberBox key={`n${r.needed_by}`} label="Needed by week" value={r.needed_by} min={1} max={52} set={(n) => edit(r.id, { needed_by: n })} />
                    </div>
                  </div>
                </div>
              );
            }
          })}</tbody>
        </table></div>
      </section>

      <section className="panel">
        <h2>Who does what, week by week</h2>
        <div className="legend">{(Object.keys(KIND) as Slot["kind"][]).map((k) => <span key={k}><i className={`bar ${k}`} />{KIND[k]}</span>)}</div>
        <div className="scroll">
          <div className="gantt" style={{ minWidth: 190 + end * 26 }}>
            <div className="lane head"><span /><div>{Array.from({ length: end }, (_, i) =>
              (i === 0 || (i + 1) % 5 === 0) && <em key={i} style={{ left: `${(i / end) * 100}%`, width: `${100 / end}%` }}>{i + 1}</em>)}</div></div>
            {lanes(plan, wb).map((lane, i) => (
              <div className="lane" key={i}><span>{lane.label}</span><div style={{ backgroundSize: `${100 / end}% 100%` }}>
                {lane.slots.map((s) => (
                  <button key={s.key} className={`bar ${s.kind}${hover && !hover.for.some((f) => s.for.includes(f)) && hover.key !== s.key ? " dim" : ""}`}
                    style={{ left: `${(s.start / end) * 100}%`, width: `calc(${((s.end - s.start) / end) * 100}% - 2px)` }}
                    title={`${s.name}, weeks ${s.start + 1} to ${s.end}`}
                    onMouseEnter={() => setHover(s)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(s)} onBlur={() => setHover(null)}>
                    <span>{s.name}</span></button>
                ))}</div></div>
            ))}
          </div>
        </div>
        <p className="soft tip" aria-live="polite">{hover
          ? <><strong>{hover.name}</strong>, weeks {hover.start + 1} to {hover.end}. {hover.kept ? "No promise needs it. You chose to keep it running."
            : `Needed for: ${hover.for.map((f) => nameOf(wb, f)).join(", ")}.`}</>
          : "Point at a bar to see which promises rest on it."}</p>
      </section>

      <div className="cols">
        <section className="panel">
          <h2>Monday morning</h2>
          <h3>Start</h3>
          {monday.length ? <ul>{monday.map((s) => <li key={s.key}>{s.name} <span className="soft">({s.role}, {weeks(s.end)})</span></li>)}</ul>
            : <p>Nothing can start.</p>}
          {plan.schedule.some((s) => s.kind === "wait") && <><h3>Ask for a signature</h3>
            <ul>{plan.schedule.filter((s) => s.kind === "wait").map((s) => <li key={s.key}>{s.name} <span className="soft">({weeks(s.end)})</span></li>)}</ul></>}
          {plan.in_progress.length > 0 && <><h3>Already running</h3>
            <ul>{plan.in_progress.map((g) => (
              <li key={g.id}><strong>{g.needed ? "Continue" : g.keep ? "Kept by you" : "Stop"}: {g.name}</strong>{" "}
                {g.needed ? "A promise needs it."
                  : g.keep ? <>No promise needs it. <button className="quiet" onClick={() => keep(g.id, false)}>Stop it</button></>
                  : <>No promise needs it. Finishing it takes {weeks(g.weeks)} ({g.role})
                    {g.cost > 0 ? ` and costs ${money(g.cost)}: ${effect(g)}.` : ` and costs the plan nothing.`}{" "}
                    <button className="quiet" onClick={() => keep(g.id, true)}>Keep it anyway</button></>}</li>
            ))}</ul></>}
        </section>
        <section className="panel">
          <h2>What would help most</h2>
          <p className="soft">Each line is a full new plan with one thing changed, compared with this one.</p>
          <div className="scroll"><table>
            <thead><tr><th>Change</th><th className="num">Gains by year end</th><th className="num">Costs for {horizon} weeks</th><th /></tr></thead>
            <tbody>{plan.levers.map((l) => (
              <tr key={l.key}><td>{l.name}{l.adds.length > 0 && <small>brings in {l.adds.map((a) => nameOf(wb, a)).join(", ")}</small>}</td>
                <td className="num">{money(l.gain)}</td><td className="num">{l.spend ? money(l.spend) : "none"}</td>
                <td>{l.key.startsWith("role:") ? <>{l.net > 0 && <span className="badge firm">Pays off</span>}{" "}
                  <button className="quiet" aria-label={`Try it: ${l.name}`} disabled={(wb.team.find((t) => `role:${t.role}` === l.key)?.people ?? 12) >= 12}
                    onClick={() => people(l.key.slice(5), 1)}>Try it</button></>
                  : l.gain > 0 ? <span className="badge firm">Worth a call</span> : <span className="soft">no hurry</span>}</td></tr>
            ))}</tbody>
          </table></div>
        </section>
      </div>
    </>
  );
}
