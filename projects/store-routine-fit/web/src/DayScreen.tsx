import { useEffect, useState } from "react";
import { call, Problem } from "./api";
import type { DayKind, Evaluation, Plan, Scenario } from "./types";
import { barLabel, chosen, clock, GROUPS, groupOf, HOLD, money, range, STATUS, type Picks } from "./view";

type Props = {
  scenario: Scenario; evals: Record<string, Evaluation>; picks: Picks; store: string;
  pick: (store: string, id: string) => void; setStore: (s: string) => void; back: () => void;
};

export function DayScreen({ scenario, evals, picks, store, pick, setStore, back }: Props) {
  const e = evals[store];
  const s = scenario.stores.find((x) => x.name === store)!;
  const [option, setOption] = useState("as_is");
  const [day, setDay] = useState<DayKind | "">("");
  const [bad, setBad] = useState("none");
  const [plan, setPlan] = useState<Plan | null>(null);
  const [problem, setProblem] = useState("");

  const firstBad = e?.days.find((d) => !d.fits)?.kind ?? e?.bad[0]?.kind ?? e?.days[0].kind;
  const kind = day || firstBad;
  const [type, person = ""] = bad.split(":");

  useEffect(() => {
    if (!kind) return;
    const stop = new AbortController();
    setProblem("");
    call<Plan>("/api/plan", {
      store: s, routine: scenario.routine, assumptions: scenario.assumptions, option, day: kind, bad: type, person,
    }, stop.signal).then(setPlan).catch((err) => {
      if (!stop.signal.aborted) setProblem(err instanceof Problem ? err.message : String(err));
    });
    return () => stop.abort();
  }, [scenario, s, option, kind, type, person]);

  if (!e) return <p>Building this store's day…</p>;
  const steps = scenario.routine.steps;
  const active = chosen(e, option)!;
  const [from, to] = plan ? range(plan.people, plan.close) : [0, 1];
  const x = (slot: number) => `${((slot - from) / (to - from)) * 100}%`;
  const w = (n: number) => `${(n / (to - from)) * 100}%`;
  const hours = Array.from({ length: (to - from) / 4 + 1 }, (_, i) => from + i * 4);
  const dropped = plan?.steps.filter((p) => p.start === null) ?? [];
  const nameOf = (id: string) => (id === "break" ? "Break" : steps.find((q) => q.id === id)?.name ?? id);

  return (
    <>
      <div className="filters">
        <label>Store<select value={store} onChange={(ev) => setStore(ev.target.value)}>
          {scenario.stores.map((q) => <option key={q.name}>{q.name}</option>)}</select></label>
        <label>Day<select value={kind} onChange={(ev) => { setDay(ev.target.value as DayKind); setBad("none"); }}>
          {e.days.map((d) => <option key={d.kind} value={d.kind}>{d.name} ({d.per_week} a week)</option>)}</select></label>
        <label>What goes wrong<select value={bad} onChange={(ev) => setBad(ev.target.value)}>
          <option value="none">Nothing, a normal day</option>
          {kind === "truck" && <option value="truck_late">The truck is two hours late</option>}
          {plan?.people.map((p) => <option key={p.name} value={`call_out:${p.name}`}>{p.name} calls out</option>)}
        </select></label>
        <label>Change tested<select value={option} onChange={(ev) => { setOption(ev.target.value); setBad("none"); }}>
          {e.options.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</select></label>
      </div>

      <h1>{store}. {plan ? plan.verdict : "building the day…"}</h1>
      <p className="lead">{option === "as_is" ? e.why : `${active.label}: ${active.detail}. ${active.passes
        ? "With this change the store passes on every day." : "This change alone does not get the store through."}`}</p>
      {e.today.length > 0 && <p className="note">Not caused by the new routine. Already today: {e.today.join("; ")}.</p>}
      {!e.complete && <p className="note">The search for fixes ran out of time. A change marked as not fitting may still work.</p>}
      {problem && <div className="alert" role="alert"><p>{problem}</p></div>}

      {plan && <>
        {dropped.length > 0 && <div className={plan.holds ? "note" : "alert"}>
          {dropped.map((d) => <p key={d.id}><b>Skipped: {d.name}.</b> Needs {d.minutes} minutes of work between {d.window[0]} and {d.window[1]}.
            Result: {d.lost}.</p>)}</div>}
        {plan.missed_breaks.length > 0 && <div className="alert"><p>No room for the break of {plan.missed_breaks.join(", ")}.</p></div>}
        {plan.cover_gap.length > 0 && <div className="alert"><p>Too few people for the selling floor from {plan.cover_gap[0]}.</p></div>}

        <div className="legend">{GROUPS.map((g) => <span key={g.id}><i className={`g-${g.id}`} />{g.label}</span>)}
          <span><i className="g-floor" />Selling floor</span></div>
        <div className="scroll"><div className="gantt" role="img" aria-label={`Who does what, ${plan.day}. The table below has the same plan.`}>
          <div className="row axis"><span /><div>{hours.map((h) => <em key={h} style={{ left: x(h) }}>{clock(h)}</em>)}</div></div>
          {plan.people.map((p) => (
            <div className={`row ${p.absent ? "absent" : ""}`} key={p.name}>
              <span>{p.name}</span>
              <div>
                <u style={{ left: x(plan.open), width: w(plan.close - plan.open) }} />
                <b className="shift" style={{ left: x(p.start), width: w(p.end - p.start) }}>{p.absent && "Not here"}</b>
                {p.parts.map((q) => (
                  <b key={`${q.step}${q.start}`} className={`g-${groupOf(q.step, steps)}`}
                    title={`${p.name}: ${nameOf(q.step)}, ${clock(q.start)} to ${clock(q.end)}`}
                    style={{ left: x(q.start), width: `calc(${w(q.end - q.start)} - 2px)` }}>
                    {barLabel(q.step, nameOf(q.step), q.end - q.start)}</b>
                ))}
              </div>
            </div>
          ))}
        </div></div>
        <p className="muted">Shaded: store open. {plan.handhelds} {plan.handhelds === 1 ? "handheld" : "handhelds"} in the store.
          The floor keeps its minimum cover all day.{!plan.proven && " Not proven within the time limit."}</p>

        <h2>The day, step by step</h2>
        <div className="scroll"><table>
          <thead><tr><th>Step</th><th>Time</th><th className="n">People</th><th>Allowed between</th><th>Locked until</th><th>On a bad day</th></tr></thead>
          <tbody>{plan.steps.map((q) => (
            <tr key={q.id} className={q.start === null ? "lost" : ""}>
              <th>{q.name}</th>
              <td>{q.start === null ? "✕ Skipped" : `${clock(q.start)} to ${clock(q.end!)}`}</td>
              <td className="n">{q.crew ?? "–"}</td>
              <td>{q.window.join(" to ")}</td>
              <td>{q.stale.length ? `Runs on old data: ${q.stale.join(", ")} was skipped`
                : q.locked_until.length ? `${q.locked_until.join(", ")} is done` : "–"}</td>
              <td>{q.protected ? "Must still happen" : "May be dropped"}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </>}

      <h2>Which change makes it fit</h2>
      <div className="scroll"><table>
        <thead><tr><th>Change</th><th>Result</th><th>Detail</th><th className="n">Paid hours</th><th className="n">Ready in</th>
          <th className="n">Saves on shorts</th><th className="n">Extra sales</th><th className="n">Hours and costs</th><th className="n">Net a week</th><th /></tr></thead>
        <tbody>{e.options.map((o) => (
          <tr key={o.id} className={o.id === option ? "on" : ""}>
            <th><button className="link" onClick={() => { setOption(o.id); setBad("none"); }}>{o.label}</button></th>
            <td><span className={`badge ${o.passes ? "go" : "no"}`}>{o.passes ? "✓ Fits" : `✕ ${STATUS.no.text}`}</span></td>
            <td className="wide">{o.detail}</td>
            <td className="n">{o.extra_hours}</td>
            <td className="n">{o.lead_days ? `${o.lead_days} days` : "now"}</td>
            {o.passes ? <><td className="n">{money(o.value.gain_shorts)}</td><td className="n">{money(o.value.gain_sales)}</td>
              <td className="n">{money(o.value.count_labour + o.value.extra_labour + o.value.other_cost)}</td>
              <td className="n"><b>{money(o.value.net)}</b></td></> : <td colSpan={4} className="muted">No value: the store would skip a step</td>}
            <td>{o.passes && (picks[store] === o.id ? "Chosen"
              : <button onClick={() => { pick(store, o.id); back(); }}>Use this change</button>)}</td>
          </tr>
        ))}</tbody>
      </table></div>
      {picks[store] !== HOLD && <div className="actions"><button onClick={() => { pick(store, HOLD); back(); }}>Hold this store</button></div>}
    </>
  );
}
