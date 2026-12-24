import type { Review, Settings } from "./api";
import { NumberField } from "./NumberField";
import { dollars } from "./view";

export function ReturnTab({ review, settings }: { review: Review; settings: (s: Partial<Settings>) => void }) {
  const { money: m, settings: s } = review;
  const net = m.value_month - m.licence_month;
  return (
    <>
      <h1>{m.timed_week} hours a week saved, counting timed tasks only.</h1>
      <p className="lead">They are worth {dollars(m.value_month)} a month against {dollars(m.licence_month)} of licences:{" "}
        {net >= 0 ? `${dollars(net)} ahead` : `${dollars(-net)} behind`}.</p>
      <div className="fields">
        <NumberField label="Licence, $ a month" value={s.licence} low={0} high={10000} whole={false} onChange={(licence) => settings({ licence })} />
        <NumberField label="Value of an hour, $" value={s.hour_value} low={0} high={10000} whole={false}
          onChange={(hour_value) => settings({ hour_value })} />
      </div>
      <dl className="facts">
        <div><dt>Claimed, not counted</dt><dd>{m.claimed_week} hours a week</dd><p>Tasks timed fewer than five times.</p></div>
        <div><dt>Cost of a weekly user</dt><dd>{m.per_steady === null ? "no weekly users" : `${dollars(m.per_steady)} a month`}</dd>
          <p>{m.licences} licences, {m.steady} people who use it weekly.</p></div>
        <div><dt>Idle licences</dt><dd>{m.idle}, {dollars(m.idle_month)} a month</dd><p>No use in the last {Math.min(8, review.weeks)} weeks.</p></div>
        <div><dt>Pays for itself at</dt><dd>{m.break_even_week === null ? "no value set" : `${m.break_even_week} hours a week`}</dd>
          <p>Licences only. Your own time is not in it.</p></div>
      </dl>
      <div className="scroll">
        <table>
          <thead><tr><th>Group</th><th className="n">Net a month</th><th className="n">Weekly users</th><th className="n">Licences</th><th className="n">Idle</th>
            <th className="n">Timed hours a week</th><th className="n">Claimed hours a week</th></tr></thead>
          <tbody>{m.groups.map((g) => (
            <tr key={g.id}><th scope="row">{g.name}</th>
              <td className={`n ${g.net_month < 0 ? "bad" : ""}`}>{dollars(g.net_month)}</td><td className="n">{g.steady}</td><td className="n">{g.licensed}</td>
              <td className="n">{g.idle}</td><td className={`n ${g.timed_week < 0 ? "bad" : ""}`}>{g.timed_week}</td>
              <td className="n">{g.claimed_week}</td></tr>
          ))}</tbody>
        </table>
      </div>
      <p className="muted">Hours are runs in the last four weeks times minutes before, less minutes with AI, less minutes spent
        checking. A month is 52 weeks divided by 12. A task that takes longer with AI is subtracted.{review.hidden.groups > 0 && " Groups of fewer than five people are not in these figures."}</p>
    </>
  );
}
