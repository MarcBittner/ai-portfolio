import type { Searched, State } from "./App";
import { type Outcome, reasonFor } from "./engine";
import { count, day, finished, firmOf, headline, names, plural, why } from "./words";

export function Answer({ state, out, found, busy, onSearch }: { state: State; out: Outcome; found: Searched | null; busy: boolean; onSearch: () => void }) {
  const { plan, order } = state;
  const tight = out.firms.filter((f) => f.slack === 0 && f.floorWeek >= 0);
  return (
    <section className={`answer ${out.belowFirms.length ? "stop" : "good"}`} aria-live="polite">
      <h2>{headline(plan, out)}</h2>
      {found?.before && (
        <p className="before">Before: {plural(found.before.firms, "firm")} and {count(found.before.files)} files below the floor, {plural(found.before.late, "late connection")}. <b>Now: {plural(out.belowFirms.length, "firm")} and {count(out.belowFiles)} files, {plural(out.latePromises.length, "late connection")}.</b></p>
      )}
      {out.belowFirms.length > 0 && (
        <ul className="why">
          {out.belowFirms.map((id) => <li key={id}><b>{firmOf(plan, id).name}</b> ({count(firmOf(plan, id).files)} files). {why(plan, id, reasonFor(plan, order, id))}</li>)}
        </ul>
      )}
      {out.latePromises.length > 0 && (
        <p><b>What this order costs:</b> {out.firms.filter((f) => f.late).map((f) => `${firmOf(plan, f.id).name} connects ${finished(plan, f.connectWeek)}, not by ${day(firmOf(plan, f.id).connectBy)}`).join("; ")}.</p>
      )}
      {tight.length > 0 && <p><b>No week to spare:</b> {names(plan, tight.map((f) => f.id))}. One failed rollout there and the firm may miss its season.</p>}
      <div className="row">
        <button className="main" onClick={onSearch} disabled={busy || Boolean(found)}>{busy ? "Trying every order..." : "Find the best order"}</button>
        <span className="soft">{found
          ? found.best.all ? `Best of all ${count(found.best.tried)} possible orders of these firms.` : `Best of ${count(found.best.tried)} orders tried. With this many firms the page does not try every order.`
          : "You see the order of the list below. The button looks for the one that leaves the fewest client files below the floor."}</span>
      </div>
      <p className="soft small">The security floor: {plan.steps.filter((s) => s.floor).map((s) => s.name).join(", ") || "no step is part of it yet"}.</p>
    </section>
  );
}
