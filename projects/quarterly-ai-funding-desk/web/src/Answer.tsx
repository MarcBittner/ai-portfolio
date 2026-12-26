import type { Change } from "./App";
import type { Plan } from "./types";
import { addRoom, amount, clearChoices, letDecide, list, usd } from "./view";

interface Props { plan: Plan; name: (id: string) => string; change: Change; choices?: number }

export function Answer({ plan, name, change, choices }: Props) {
  const t = plan.totals;
  const days = plan.resources.filter((r) => r.resource !== "funds" && r.next_extra !== null);
  const tight = days.sort((a, b) => b.next_gain / b.next_extra! - a.next_gain / a.next_extra!)[0];
  const usual = plan.by_claim;
  const o = plan.override;
  return (
    <section className="answer" id="answer">
      <h2>Fund {plan.funded.length} of {plan.asks.length} {plan.asks.length === 1 ? "ask" : "asks"}: {usd(t.stands_funded)} a year stands up.
        {" "}Sponsors claim {usd(t.claimed)}{plan.asks.length > 1 && <> for all {plan.asks.length}</>}.</h2>
      {tight && <p><b>{tight.label} is the limit.</b> {amount(tight.resource, tight.next_extra!)} more would bring in {list(tight.next_in.map(name))}
        {tight.next_out.length > 0 && <> in place of {list(tight.next_out.map(name))}</>}, worth {usd(tight.next_gain)} in the first year.</p>}
      {usual && <p>First-year result after all costs: <b>{usd(t.net_funded)}</b>. Going down the list by claimed benefit instead
        gives <b>{usd(usual.net)}</b>{usual.stuck.length > 0 && <>, and {list(usual.stuck.map(name))} could not start because needed work
        was left out</>}.</p>}
      {o && <div className="note">
        <p><b>Your own choices {o.costs >= 0.5 ? <>cost {usd(o.costs)} in the first year.</> : <>do not change the money.</>}</b>
          {o.pushed_out.length > 0 && <> Out because of them: {list(o.pushed_out.map(name))}.</>}
          {o.came_in.length > 0 && <> In because of them: {list(o.came_in.map(name))}.</>}</p>
        <button onClick={() => void change(clearChoices)}>Clear my choices ({choices})</button>
      </div>}
    </section>
  );
}

export function NoFit({ plan, name, change, choices }: Props) {
  const label = (r: string) => plan.resources.find((x) => x.resource === r)?.label ?? r;
  return (
    <section className="answer stopit" id="answer" role="status">
      <h2>No plan fits. {plan.conflict || `The work that has to happen needs ${list((plan.shortages ?? []).map((s) => `${amount(s.resource, s.short)} more from ${label(s.resource)}`))}.`}</h2>
      <p>In the plan whatever happens: {list((plan.required ?? []).map(name))}. Nothing else can be decided until this fits.</p>
      <div className="row">
        {(plan.shortages ?? []).length > 0 && <button className="main" onClick={() => void change((d) =>
          plan.shortages!.reduce((x, s) => addRoom(x, s.resource, s.short), d))}>
          Add {list(plan.shortages!.map((s) => `${amount(s.resource, s.short)} to ${label(s.resource)}`))}</button>}
        {(plan.let_go ?? []).map((id) => <button key={id} onClick={() => void change((d) => letDecide(d, id))}>Let go of {name(id)}</button>)}
        {!!choices && <button onClick={() => void change(clearChoices)}>Clear my choices ({choices})</button>}
      </div>
    </section>
  );
}

export function Since({ plan, name, keep, choices }: Omit<Props, "change"> & { keep: (ids: string[]) => void }) {
  const s = plan.since!;
  const why = (id: string) => plan.asks.find((r) => r.id === id)?.why ?? "It is no longer on the agenda.";
  const label = (r: string) => plan.resources.find((x) => x.resource === r)?.label ?? r;
  if (!s.causes.length) return (
    <section className="panel good" id="since" role="status"><h2>Decision recorded</h2>
      <p>These funding decisions are now promises. Change something, and this box shows which of them break and why.</p></section>
  );
  const calm = !s.broken.length && !s.added.length;
  return (
    <section className={`panel ${calm ? "good" : "warn"}`} id="since" role="status">
      <h2>{s.broken.length ? `The ${choices ? "" : "best "}plan now breaks ${s.broken.length} recorded ${s.broken.length === 1 ? "promise" : "promises"}`
        : calm ? "The recorded decision still holds" : "The recorded promises still hold, and there is room for more"}</h2>
      <p><b>What changed:</b> {s.causes.join("; ")}.
        {s.overshoot.length > 0 && <> The recorded plan now needs {list(s.overshoot.map((o) => `${amount(o.resource, o.short)} more from ${label(o.resource)}`))}.</>}</p>
      {s.broken.length > 0 && <ul>{s.broken.map((id) => <li key={id}><b>{name(id)}</b> was promised and is now out. {why(id)}</li>)}</ul>}
      {s.added.length > 0 && <p>New in the plan: {list(s.added.map(name))}.</p>}
      {s.fewest && <div className="note">
        <p><b>You can break fewer.</b> Tell only {list(s.fewest.broken.map(name))} to wait and keep the rest. That costs {usd(s.fewest.costs)} in
          the first year against the best plan.</p>
        <button className="main" onClick={() => keep(s.fewest!.keep)}>Keep the other promises</button>
      </div>}
    </section>
  );
}
