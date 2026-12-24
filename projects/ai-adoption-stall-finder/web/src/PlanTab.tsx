import type { Review, Settings } from "./api";
import { NumberField } from "./NumberField";
import { plural } from "./view";

export function PlanTab({ review, settings, insist, undo, open }: {
  review: Review; settings: (s: Partial<Settings>) => void; insist: (id: string, on: boolean) => void;
  undo: () => void; open: (id: string) => void;
}) {
  const { plan: p, settings: s, headline: h } = review;
  const weeks = Array.from({ length: s.weeks }, (_, i) => i + 1);
  const columns = { gridTemplateColumns: `repeat(${s.weeks}, minmax(0, 1fr))` };
  const assumed = review.groups.flatMap((g) => g.links.filter((l) => l.status === "assumed")
    .map((l) => `${g.name}, ${l.label.toLowerCase()}`));
  return (
    <>
      <h1>{p.chosen.length + p.left_out.length === 0 ? "No group needs a fix this quarter." :
        p.chosen.length === 0 ? "Nothing fits in this quarter." :
        `${plural(p.chosen.length, "group")} ${p.chosen.length === 1 ? "fits" : "fit"} in ${p.hours_used} of your ${s.hours} hours.`}</h1>
      <p className="lead">
        {p.gain_hours > 0 ? `Worth about ${p.gain_hours} hours a week if each group reaches the goal.` : "No timed hours to gain yet."}
        {" "}{p.days_used} of {plural(s.days, "travel day")} used.
        {h.booked > 0 && ` The ${plural(h.booked, "booked workshop")} alone would take ${h.booked_hours} hours and ${h.booked_days} days, and ${h.booked - h.hold || "none"} would help.`}
      </p>
      <div className="fields">
        <NumberField label="Your hours this quarter" value={s.hours} low={0} high={500} onChange={(hours) => settings({ hours })} />
        <NumberField label="Travel days" value={s.days} low={0} high={60} onChange={(days) => settings({ days })} />
        <NumberField label="Weeks" value={s.weeks} low={1} high={26} onChange={(w) => settings({ weeks: w })} />
        <NumberField label="Weekly use goal (%)" value={s.goal} low={5} high={100} onChange={(goal) => settings({ goal })} />
      </div>
      {assumed.length > 0 && <p className="warn" role="status">This plan takes as fixed what you assumed: {assumed.join("; ")}.{" "}
        <button onClick={undo}>Undo all</button></p>}
      {p.price_of_must > 0 && <p className="warn" role="status">What you insist on costs {p.price_of_must} {p.price_unit} against the best plan.</p>}
      {p.chosen.length > 0 && (
        <div className="scroll">
          <div className="gantt">
            <div className="line head"><span>Group</span><span>Your time</span>
              <div className="track" style={columns}>{weeks.map((w) => <i key={w}>{w}</i>)}</div><span>Saves a week</span></div>
            {p.chosen.map((g) => (
              <div className="line" key={g.id}>
                <span><button className="name" onClick={() => open(g.id)}>{g.name}</button>
                  {g.unsafe && <small>Always in: unsafe use</small>}
                  {g.must && <small>You insist <button onClick={() => insist(g.id, false)}>Stop insisting</button></small>}</span>
                <span>{g.hours} h, {g.days} d</span>
                <div className="track" style={columns}>
                  {g.steps.map((x) => (
                    <div key={x.action} className="step" title={`${x.title}, week ${x.start} to ${x.end}`}
                      style={{ gridColumn: `${x.start} / ${x.end + 1}` }}>
                      {x.days > 0 && <i style={{ width: `${(100 * Math.ceil(x.days / 5)) / x.weeks}%` }} />}
                    </div>
                  ))}
                </div>
                <span>{g.gain_hours} h</span>
                <ul>{g.steps.map((x) => (
                  <li key={x.action}><b>{x.start === x.end ? `Week ${x.start}` : `Weeks ${x.start} to ${x.end}`}</b> {x.title}</li>
                ))}</ul>
              </div>
            ))}
          </div>
        </div>
      )}
      <p className="muted"><span className="wide">Orange marks a week with a visit. </span>The plan never puts you at two sites in
        one week. It does not spread your hours evenly over the weeks. Hours, days and weeks for each fix are fixed estimates.</p>
      <h2>Not this quarter</h2>
      {p.left_out.length === 0 && <p>No group that needs a fix was left out.</p>}
      <ul className="left">
        {p.left_out.map((g) => (
          <li key={g.id}>
            <div><button className="name" onClick={() => open(g.id)}>{g.name}</button>
              <p>{g.must && <b>You insist on it, but it does not fit. </b>}{g.why} {g.gain_hours > 0 && `Worth about ${g.gain_hours} hours a week.`}</p></div>
            {g.must ? <button onClick={() => insist(g.id, false)}>Stop insisting</button>
              : <button onClick={() => insist(g.id, true)}>Insist on it</button>}
          </li>
        ))}
      </ul>
    </>
  );
}
