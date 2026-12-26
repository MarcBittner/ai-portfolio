import type { ReactNode } from "react";
import { HORIZON, LAST_START, type Commitment, type Plan } from "./engine/model";
import { forecastOf, type Option, type StartLine } from "./engine/options";
import { slip, type Week } from "./engine/team";
import { addWeeks, fridayOf, mondayOf } from "./engine/time";

const at = (week: number) => `${(Math.min(Math.max(week, 0), LAST_START + 2) / (LAST_START + 2)) * 100}%`;
const weeks = (n: number) => `${n} ${n === 1 ? "week" : "weeks"}`;

interface Props {
  plan: Plan;
  option: Option;
  team: string;
  setTeam: (t: string) => void;
  open: string | null;
  setOpen: (id: string | null) => void;
  price?: Record<string, number>;
  hold: (c: Commitment, held: boolean) => void;
}

export function TeamBoard({ plan, option, team, setTeam, open, setOpen, price, hold }: Props) {
  const found = option.teams[team] ?? option.teams[plan.teams[0].name];
  const lines = option.lines.filter((l) => l.start.team === team);
  const today = plan.people.filter((p) => p.team === team).length;
  const inTime = lines.filter((l) => l.week !== null && l.week <= plan.targetWeek).length;
  const leaving = plan.people.filter((p) => p.team === team && p.leaves !== null && p.leaves <= plan.targetWeek).length;
  const commitments = plan.commitments.filter((c) => c.team === team);
  const row = (id: string, label: ReactNode, track: ReactNode, detail: ReactNode, bad: boolean) => (
    <div key={id} id={`row-${id}`} className={open === id ? "row open" : "row"}>
      <button className="rowbutton" aria-expanded={open === id} onClick={() => setOpen(open === id ? null : id)}>
        <span className="label">
          {bad && <i className="flag" aria-label="problem">!</i>}
          {label}
        </span>
        <span className="track">
          <Grid plan={plan} />
          {track}
        </span>
      </button>
      {open === id && <div className="detail">{detail}</div>}
    </div>
  );

  return (
    <section className="panel">
      <h2>Team by team</h2>
      <div className="tabs" role="group" aria-label="Team">
        {plan.teams.map((t) => {
          const bad =
            option.teams[t.name].run.noBuddy.length > 0 || option.teams[t.name].run.overWeeks > 0 ||
            plan.commitments.some((c) => c.team === t.name && c.held && slip(forecastOf(option.teams, c)) > 0);
          return (
            <button key={t.name} aria-pressed={t.name === team} className={t.name === team ? "on" : ""} onClick={() => (setTeam(t.name), setOpen(null))}>
              {bad && <i className="flag" aria-label="problem">!</i>}
              {t.name}
            </button>
          );
        })}
      </div>
      <p>
        {today} people today, {today - leaving + inTime} by {mondayOf(plan.monday, plan.targetWeek)}. Press a row to see why.
      </p>
      <div className="legend">
        <span><i className="wish" /> planned start</span>
        <span><i className="buddy" /> with a buddy</span>
        <span><i className="alone" /> nobody free to be a buddy</span>
        <span><i className="learn" /> still learning</span>
        <span><i className="due" /> due date</span>
        <span><i className="ends" /> work ends</span>
        <span><i className="after" /> after {mondayOf(plan.monday, plan.targetWeek)}</span>
      </div>
      <div className="scroll" tabIndex={0} role="region" aria-label={`${team}, week by week`}>
        <div className="board">
          <div className="row head">
            <span className="label">Start</span>
            <span className="track">
              <Grid plan={plan} names />
            </span>
          </div>
          {lines.map((l) => row(l.start.id, <StartLabel plan={plan} line={l} />, <StartTrack plan={plan} option={option} line={l} />, <StartDetail plan={plan} option={option} line={l} />, l.reasons.length > 0 && option.key === "written"))}
          <div className="row head">
            <span className="label">Reports and room</span>
          </div>
          {row(
            `reports-${team}`,
            <>Reports to managers</>,
            <Reports all={found.run.weeks} />,
            <ReportsDetail plan={plan} all={found.run.weeks} />,
            found.run.overWeeks > 0,
          )}
          {commitments.length > 0 && (
            <div className="row head">
              <span className="label">Promised dates</span>
            </div>
          )}
          {commitments.map((c) => {
            const f = forecastOf(option.teams, c);
            const late = slip(f);
            return row(
              c.id,
              <span title={c.name}>{c.name}</span>,
              <>
                <span className={late ? "span late" : "span early"} style={{ left: at(Math.min(c.due, f.finish ?? HORIZON) + 1), right: `calc(100% - ${at(Math.max(c.due, f.finish ?? HORIZON) + 1)})` }} />
                <span className="due" style={{ left: at(c.due + 1) }} />
                <span className="ends" style={{ left: at((f.finish ?? HORIZON) + 1) }} />
                <span className="says" style={{ left: `calc(${at(Math.max(c.due, f.finish ?? HORIZON) + 1)} + 12px)` }}>
                  {late === Infinity ? "does not end" : late ? `${weeks(late)} late` : f.finish === c.due ? "just kept" : `${weeks(c.due - f.finish!)} early`}
                </span>
              </>,
              <CommitmentDetail plan={plan} option={option} c={c} price={price?.[c.id]} hold={hold} />,
              late > 0,
            );
          })}
        </div>
      </div>
    </section>
  );
}

function Grid({ plan, names }: { plan: Plan; names?: boolean }) {
  const quarters: { w: number; quarter: string }[] = [];
  let before = "";
  for (let w = 0; w <= LAST_START; w++) {
    const [year, month] = addWeeks(plan.monday, w).split("-");
    const quarter = `Q${Math.ceil(Number(month) / 3)} ${year}`;
    if (quarter !== before) quarters.push({ w, quarter });
    before = quarter;
  }
  return (
    <>
      {quarters.map((q, i) => (
        <span key={q.w} className="tick" style={{ left: at(q.w) }}>
          {names && (quarters[i + 1]?.w ?? LAST_START) - q.w > 5 ? q.quarter : ""}
        </span>
      ))}
      <span className="after" style={{ left: at(plan.targetWeek + 1) }} />
    </>
  );
}

const StartLabel = ({ plan, line: { start: s, week } }: { plan: Plan; line: StartLine }) => (
  <span>
    <b>{s.id}</b> {s.role === "manager" ? "manager" : s.level}, {s.place}
    <span className="when">{week === null ? "no workable week" : `starts ${mondayOf(plan.monday, week)}`}</span>
  </span>
);

function StartTrack({ plan, option, line: { start: s, week } }: { plan: Plan; option: Option; line: StartLine }) {
  const r = plan.rules;
  if (week === null) return <span className="wish" style={{ left: at(s.week) }} />;
  const run = option.teams[s.team].run;
  const buddy = run.buddies[s.id];
  const help = s.role === "manager" ? 0 : r.buddyWeeks;
  const learn = s.role === "manager" ? r.managerSettles : r.rampWeeks * (buddy ? 1 : r.noBuddyStretch);
  return (
    <>
      {week !== s.week && <span className="wish" style={{ left: at(s.week) }} />}
      <span className="learn" style={{ left: at(week), right: `calc(100% - ${at(week + learn)})` }} />
      {help > 0 && (
        <span className={buddy ? "buddy" : "alone"} style={{ left: at(week), right: `calc(100% - ${at(week + help)})` }}>
          {buddy ?? "nobody"}
        </span>
      )}
      {s.signed && <span className="says" style={{ left: `calc(${at(week + learn)} + 4px)` }}>signed</span>}
    </>
  );
}

function StartDetail({ plan, option, line: { start: s, week, reasons } }: { plan: Plan; option: Option; line: StartLine }) {
  const buddy = option.teams[s.team].run.buddies[s.id];
  return (
    <>
      <p>
        <b>
          {s.id}, {s.role === "manager" ? "manager" : `${s.level} engineer`} in {s.place}
        </b>
        {s.role === "engineer" && (s.cleared ? ", cleared" : `, not cleared: cleared work has to wait ${weeks(plan.rules.clearanceWeeks)} after the first day`)}.{" "}
        {s.signed ? `The offer is signed, so the start on ${mondayOf(plan.monday, s.week)} cannot move.` : `Planned for ${mondayOf(plan.monday, s.week)}.`}
      </p>
      {option.key !== "written" && week === null && <p>No start week up to {mondayOf(plan.monday, LAST_START)} works with the rest of this plan.</p>}
      {option.key !== "written" && week !== null && week !== s.week && (
        <p>
          Start on <b>{mondayOf(plan.monday, week)}</b>. Open the seat by {mondayOf(plan.monday, week - plan.rules.leadWeeks)}.{buddy && ` The buddy is ${buddy}.`}
        </p>
      )}
      {reasons.length > 0 && (
        <>
          <p>{option.key === "written" ? "What breaks:" : `Why not ${mondayOf(plan.monday, s.week)}, with the other starts where they are now:`}</p>
          <ul>
            {reasons.map((r) => (
              <li key={r.text}>{r.text}</li>
            ))}
          </ul>
        </>
      )}
      {!reasons.length && (
        <p>
          The planned week works.{buddy && ` The buddy is ${buddy} until ${mondayOf(plan.monday, (week ?? s.week) + plan.rules.buddyWeeks)}.`}
        </p>
      )}
    </>
  );
}

function Reports({ all }: { all: Week[] }) {
  const part = all.slice(0, LAST_START + 2);
  const top = Math.max(1, ...part.map((w) => Math.max(w.reports, w.room)));
  const line = part.map((w, i) => `${i ? "L" : "M"}${i} ${40 - (w.room / top) * 36}H${i + 1}`).join("");
  return (
    <svg className="reports" viewBox={`0 0 ${part.length} 40`} preserveAspectRatio="none" aria-hidden="true">
      {part.map((w, i) => (
        <rect key={i} x={i} width={0.8} y={40 - (w.reports / top) * 36} height={(w.reports / top) * 36} className={w.reports > w.room ? "over" : "under"} />
      ))}
      <path d={line} className="room" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function ReportsDetail({ plan, all }: { plan: Plan; all: Week[] }) {
  const changes = all.map((w, i) => ({ ...w, i })).filter((w, k) => k === 0 || w.reports !== all[k - 1].reports || w.room !== all[k - 1].room);
  const over = all.slice(0, LAST_START + 2).filter((w) => w.reports > w.room).length;
  return (
    <>
      <p>
        Bars are reports, the line is what the settled managers can carry at {plan.rules.reports} each.{" "}
        {over ? `The team is over the limit in ${weeks(over)}.` : "The team stays within the limit."}
      </p>
      <table>
        <thead>
          <tr><th>From</th><th>Reports</th><th>Room</th></tr>
        </thead>
        <tbody>
          {changes.map((w) => (
            <tr key={w.i} className={w.reports > w.room ? "bad" : ""}>
              <td>{mondayOf(plan.monday, w.i)}</td><td>{w.reports}</td><td>{w.room}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function CommitmentDetail({ plan, option, c, price, hold }: { plan: Plan; option: Option; c: Commitment; price?: number; hold: Props["hold"] }) {
  const f = forecastOf(option.teams, c);
  const until = option.teams[c.team].run.weeks.slice(0, c.due + 1);
  const sum = (key: "heads" | "learning" | "buddying" | "interviews" | "upkeep") => until.reduce((n, w) => n + w[key], 0);
  const show = (n: number) => String(Math.round(n));
  const parts = { heads: sum("heads"), learning: sum("learning"), buddying: sum("buddying"), interviews: sum("interviews"), upkeep: sum("upkeep") };
  return (
    <>
      <p>
        <b>{c.name}</b>: {c.effort} engineer-weeks left{c.cleared ? ", for cleared people only" : ""}. Due {fridayOf(plan.monday, c.due)}, ends{" "}
        <b>{f.finish === null ? "not within three years" : fridayOf(plan.monday, f.finish)}</b>. A headcount sheet that counts each start as a full engineer
        from day one says {f.sheetFinish === null ? "never" : fridayOf(plan.monday, f.sheetFinish)}.
      </p>
      <table>
        <caption>Engineer-weeks of the team until the due date</caption>
        <tbody>
          <tr><td>People on the headcount sheet</td><td>{show(parts.heads)}</td></tr>
          <tr><td>New people still learning</td><td>−{show(parts.learning)}</td></tr>
          <tr><td>Buddies helping them</td><td>−{show(parts.buddying)}</td></tr>
          <tr><td>Interviews for later starts</td><td>−{show(parts.interviews)}</td></tr>
          <tr><td>On-call and upkeep</td><td>−{show(parts.upkeep)}</td></tr>
          <tr><th>Left for promised work</th><th>{show(parts.heads - parts.learning - parts.buddying - parts.interviews - parts.upkeep)}</th></tr>
        </tbody>
      </table>
      {c.cleared && <p>People without a clearance cannot work on this, so not all of it counts here.</p>}
      <label className="hold">
        <input type="checkbox" checked={c.held} onChange={(e) => hold(c, e.target.checked)} /> Hold this date
      </label>
      {c.held && price !== undefined && (
        <p>{price ? `Holding it keeps ${price} ${price === 1 ? "person" : "people"} from starting by ${mondayOf(plan.monday, plan.targetWeek)}.` : "Holding it keeps nobody from starting in time."}</p>
      )}
      {!c.held && <p>The date is free to move. The planner does not protect it.</p>}
    </>
  );
}
