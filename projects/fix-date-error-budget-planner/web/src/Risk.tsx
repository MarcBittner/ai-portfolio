import { useEffect, useState } from "react";
import { call } from "./api";
import type { Option, Options, Plan, Row, Week } from "./types";
import { dead, RANKS } from "./view";

interface Props { week: Week; plan: Plan; busy: boolean; change: (w: Week, what: string) => Promise<boolean> }

export function Risk({ week, plan, busy, change }: Props) {
  const off = plan.changes.filter((c) => c.state === "late" || c.state === "missed").sort((a, b) => b.points - a.points);
  return (
    <section>
      <div className="verdict">
        <p className={off.length ? "big bad" : "big good"}>
          {plan.in_scope === 0 ? "No date falls in these two weeks" : off.length
            ? `${off.length} of ${plan.in_scope} ${plan.in_scope === 1 ? "date" : "dates"} will be missed`
              : plan.in_scope === 1 ? "The one date is met" : `All ${plan.in_scope} dates are met`}</p>
        <p>{off.length
          ? `${plan.proven ? "This is the best plan under the current rules." : "The planner ran out of time, so a better plan may exist."} Each card says why a date slips and what would save it. Press a step to plan again with it.`
          : "Log an outage to see what the plan gives up first."}
        {" "}{!off.length && !plan.proven && "The search stopped at its time limit, so a better plan may exist. "}
        {plan.broken.length > 0 && <b>Do not use this plan: {plan.broken.join("; ")}</b>}</p>
      </div>
      <div className="split">
        <div className="cards">
          {off.map((c) => <Card key={c.id} row={c} week={week} plan={plan} busy={busy} change={change} />)}
          {!off.length && <p className="card ok">Nothing to ask for. The notes for the clients are below the calendar.</p>}
        </div>
        <Outage week={week} busy={busy} change={change} />
      </div>
    </section>
  );
}

function Card({ row, week, plan, busy, change }: Props & { row: Row }) {
  const [found, setFound] = useState<Options | null>(null);
  const [error, setError] = useState("");
  const [all, setAll] = useState(false);
  const [tries, setTries] = useState(0);
  useEffect(() => {
    let live = true;
    const stop = new AbortController();
    setFound(null); setError(""); setAll(false);
    call<Options>("/api/options", { week, change: row.id }, stop.signal)
      .then((o) => { if (live) setFound(o); }).catch((e: Error) => { if (live) setError(e.message); });
    return () => { live = false; stop.abort(); };
  }, [week, row.id, tries]);
  const client = plan.clients.find((c) => c.id === row.client)!;
  const helps = found?.options.filter((o) => o.helps) ?? [];
  const ask = (o: Option) => o.week && void change(o.week, `${o.label}.`);
  const reasons = [...new Set(row.days.filter((d) => d.why !== "no window").map((d) => `${d.label}: ${d.text}`))];
  return (
    <article className="card">
      <p className="rank">{RANKS[row.rank]} · {client.name}</p>
      <h3>{row.title}</h3>
      <p>Due <b>{row.due_label}</b>. {row.day_label ? <>This plan has it on <b>{row.day_label}</b>.</>
        : <b>It has no place in this plan.</b>} Needs {row.downtime} min of downtime and {row.hours} h of work.</p>
      {reasons.length > 0 && <p className="why">{reasons.slice(0, 4).join(". ")}{reasons.length > 4 && ". And more below"}.</p>}
      {error && <p className="error" role="alert">{error} <button onClick={() => setTries(tries + 1)}>Try again</button></p>}
      {!found && !error && <p className="soft">Testing what would save it…</p>}
      {found?.passed && <p>The date has already passed. Only the client can accept a late date now. Use the note below.</p>}
      {helps.length > 0 && <>
        <p className="soft">What would save the date:</p>
        <ul className="options">{helps.slice(0, all ? undefined : 3).map((o) => (
          <li key={o.label}><button className="go" disabled={busy} onClick={() => ask(o)}>{o.label}</button>
            <span>{o.who === "client" ? "Ask the client. " : "Your decision. "}Then it {o.effect}.
              {o.hurts.length > 0 && <b> But it costs the date of: {o.hurts.join(", ")}.</b>}</span></li>))}</ul>
        {found?.cut && <p className="soft">The search stopped at its time limit, so other steps may exist.</p>}
        {helps.length > 3 && <button className="link" onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show ${helps.length - 3} more`}</button>}
      </>}
      {found && !found.passed && !helps.length && <p><b>{found.cut ? "The search ran out of time before it found a step that helps."
        : found.none ? "None of the steps tested saves this date, alone or combined. It cannot be met, or meeting it would cost more than it saves."
          : "No single step and no pair of steps saves this date."}</b> Agree a late date with the client. The note below has the numbers.</p>}
      <details><summary>Day by day, and what does not help</summary>
        <ul className="plain">{row.days.map((d) => <li key={d.label}><b>{d.label}</b> {d.text}</li>)}</ul>
        {dead(found?.options ?? []).map((g) => <p key={g.effect}><b>Tested, but {g.effect}:</b> {g.labels.join("; ")}.</p>)}
      </details>
    </article>
  );
}

function Outage({ week, busy, change }: Omit<Props, "plan">) {
  const [client, setClient] = useState("grants");
  const [minutes, setMinutes] = useState("4");
  const [error, setError] = useState("");
  const picked = week.clients.find((c) => c.id === client) ?? week.clients[0];
  const log = () => {
    const m = Number(minutes);
    if (!(m >= 1 && m <= 1440)) { setError("Enter minutes from 1 to 1440."); return; }
    setError("");
    void change({ ...week, incidents: [...week.incidents, { client: picked.id, date: week.start, minutes: m, note: "Logged on the first day" }] },
      `Outage of ${m} min logged for ${picked.name}.`);
  };
  return (
    <aside className="card">
      <h3>Something broke?</h3>
      <p>Log the outage. It uses up error budget from the first day, and the plan is made again.</p>
      <label>Client<select value={picked.id} onChange={(e) => setClient(e.target.value)}>
        {week.clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
      <label>Minutes down<input type="number" min="1" max="1440" value={minutes} onChange={(e) => setMinutes(e.target.value)} /></label>
      {error && <p className="error" role="alert">{error}</p>}
      <button disabled={busy} onClick={log}>Log outage</button>
    </aside>
  );
}
