import { asks, axisStart, DECISION, firstToOpen, GROUPS, HUBS, money, SKILLS } from "./logic";
import type { Edit, HubId, Plan, Review, Rules, Skill } from "./types";
import { NumberField, Range } from "./ui";

export function Gate({ review, plan, change }: { review: Review; plan: Plan; change: (edit: Edit) => void }) {
  const setRule = (key: keyof Rules, v: number) => change((q) => ({ ...q, rules: { ...q.rules, [key]: v } }));
  const start = axisStart(review.bets, plan.bets);
  const open = firstToOpen(plan.bets);
  const first = review.bets.find((b) => b.id === open);
  const firstResult = plan.bets.find((b) => b.id === open);
  const bets = new Map(review.bets.map((b) => [b.id, b]));
  return (
    <>
      <section className="lead">
        <p className="who">For the leader of an AI product and engineering group, before the gate meeting</p>
        <h1>{plan.headline}</h1>
        <p>The squads bring slides. This desk reads the model gateway log instead, then checks if two hubs have the people.
          A squad that stays on a weak bet holds specialists that a proven one needs.</p>
        <div className="figures">
          <p><b>{money(plan.net)}</b> a year from the work that starts now, after model cost</p>
          {plan.hire && <p>{plan.hire}</p>}
        </div>
        {plan.change && <p className="change" role="status"><b>Your calls:</b> {plan.change}</p>}
        {first && firstResult && <a className="go" href={`#/bet/${first.id}`}>
          Open {first.name}: {first.asks === "continue" ? `it asks for ${asks(first, review)}` : "its slide and its log differ"}</a>}
      </section>

      <section>
        <div className="titles">
          <h2>The bets at the gate</h2>
          <p className="legend"><span><i className="k-claim" /> on the slide</span><span><i className="k-dot" /> in the log, with its range</span>
            <span><i className="k-bar" /> the bar set at the start</span></p>
        </div>
        <p className="muted">Kept means used without rework. The range shows how far off the log can be, given how few cases it holds:
          a bet passes when even its low end reaches the bar.</p>
        <div className="gate">
          {GROUPS.map((g) => {
            const rows = plan.bets.filter((r) => g.kinds.includes(r.decision)).sort((a, b) => b.net - a.net);
            return rows.length > 0 && <div key={g.title} className={`group ${g.kinds[0]}`}>
              <h3>{g.title}</h3>
              {rows.map((r) => {
                const b = bets.get(r.id);
                return b && <a key={r.id} className="row" href={`#/bet/${r.id}`}>
                  <span className="name"><b>{b.name}</b><small>{b.function}, {HUBS[b.hub]}</small><small>Asks: {asks(b, review).toLowerCase()}</small></span>
                  <span className="mark"><Range bet={b} result={r} start={start} />
                    <small className="ends"><span>{start}%</span><span>share of answers people kept</span><span>100%</span></small></span>
                  <span className="says"><em className={`tag ${r.decision}`}>{DECISION[r.decision]}{r.decision === "continue" ? `, ${r.weeks} ${r.weeks === 1 ? "week" : "weeks"}` : ""}</em>
                    {r.overruled && <em className="yours">your call</em>}
                    <span>{r.why}</span></span>
                </a>;
              })}
            </div>;
          })}
          {!plan.bets.length && <p>There is no bet in this review. Press <b>Reset sample data</b>, or load your own.</p>}
        </div>
      </section>

      <PeopleTable review={review} plan={plan} change={change} />

      <section>
        <h2>The gate rules</h2>
        <p className="muted">Change one and every decision is worked out again.</p>
        <div className="fields">
          <NumberField label="Longest extension, weeks" value={review.rules.extension_weeks} min={1} max={12} whole onChange={(v) => setRule("extension_weeks", v)} />
          <NumberField label="Spend through the gateway, at least %" value={review.rules.gateway_pct} min={0} max={100} onChange={(v) => setRule("gateway_pct", v)} />
          <NumberField label="Active people for a Labs bet, at least" value={review.rules.min_people} min={1} max={1000} whole onChange={(v) => setRule("min_people", v)} />
          <NumberField label="Cases of one person, at most %" value={review.rules.top_share_pct} min={1} max={100} onChange={(v) => setRule("top_share_pct", v)} />
          <NumberField label="Extra effort when the other hub helps, %" value={review.rules.handover_pct} min={0} max={200} onChange={(v) => setRule("handover_pct", v)} />
        </div>
      </section>
    </>
  );
}

function PeopleTable({ review, plan, change }: { review: Review; plan: Plan; change: (edit: Edit) => void }) {
  const set = (hub: HubId, skill: Skill, v: number) => change((q) => ({ ...q, hubs: { ...q.hubs, [hub]: { ...q.hubs[hub], [skill]: v } } }));
  return (
    <section>
      <h2 id="people">The people for the next 12 weeks</h2>
      <p className="muted">In person-weeks. Squads that stop, move or wait count as free. A squad that continues is held until its weeks are over.
        Change <b>People on the bench</b> to see who else could start. Shaded rows have fewer than 6 person-weeks left.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Skill</th><th>Hub</th><th>People on the bench</th><th>Has</th><th>Held by squads that continue</th><th>On work that goes</th><th>Lent to the other hub</th><th>Left</th></tr></thead>
          <tbody>
            {(Object.keys(SKILLS) as Skill[]).flatMap((s) => (["east", "west"] as HubId[]).map((h) => {
              const r = plan.people.find((p) => p.skill === s && p.hub === h)!;
              return <tr key={s + h} className={r.left < 6 ? "tight" : ""}>
                <td>{h === "east" ? SKILLS[s] : <span className="again">{SKILLS[s]}</span>}</td><td>{HUBS[h]}</td>
                <td><NumberField bare whole label={`${SKILLS[s]} on the bench in ${HUBS[h]}`} value={review.hubs[h][s]} min={0} max={50} onChange={(v) => set(h, s, v)} /></td>
                <td>{r.have}</td><td>{r.held || "–"}</td><td>{r.used || "–"}</td><td>{r.lent || "–"}</td><td><b>{r.left}</b></td>
              </tr>;
            }))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
