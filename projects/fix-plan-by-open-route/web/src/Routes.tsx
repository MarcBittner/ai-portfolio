import { chain, cutters, customersOf, type Model } from "./engine/graph";
import type { World } from "./engine/parse";
import { many, type Plan } from "./engine/plan";
import { NotJudged } from "./Plan";

export function RoutesView({ world, model, plan }: { world: World; model: Model; plan: Plan }) {
  const done = new Set(plan.chosen.map((t) => t.id));
  const isOpen = (r: { door: string; store: string }) => plan.after.routes.some((x) => x.door === r.door && x.store === r.store);
  const routes = [...plan.before.routes].sort((a, b) => Number(isOpen(b)) - Number(isOpen(a)) || customersOf(model, [b.store]) - customersOf(model, [a.store]));
  const shut = world.stores.filter((s) => !plan.before.stores.includes(s.name));
  return (
    <>
      <h2>{routes.length ? `${many(routes.length, "route")} from the internet to customer data` : "No route from the internet to customer data was found"}</h2>
      <p>A route is one way in and one place with customer data. Each step names the line in your files that allows it. Press a route to see its steps.</p>
      {routes.map((r) => {
        const open = isOpen(r);
        const steps = chain(model, r, open ? done : undefined);
        return (
          <details key={`${r.door} ${r.store}`} className={open ? "route open" : "route"} open={r === routes[0]}>
            <summary>
              <span><b>{r.door}</b> → <b>{r.store}</b></span>
              <span>{many(customersOf(model, [r.store]), "customer")}</span>
              <span className={open ? "state bad" : "state good"}>{open ? "Stays open" : "Cut by this plan"}</span>
            </summary>
            <ol>{steps.map((s) => {
              const cut = cutters(model, s);
              return (
                <li key={s.text}>
                  {s.text}
                  <small>{s.file}: {s.proof}</small>
                  {s.assumed.map((a) => <small key={a} className="late">Assumed: {a}.</small>)}
                  {cut.length > 0 && <small className="cuts">{cut.map((id) => <span key={id} className={done.has(id) ? "cut in" : "cut"}>{id} {done.has(id) ? "works here, this week" : "would work here, waits"}</span>)}</small>}
                </li>);
            })}</ol>
            {open && steps.every((s) => !cutters(model, s).length) && <p className="alert">No open ticket works on this route. Write one for the step that is easiest to take away.</p>}
          </details>);
      })}
      {shut.length > 0 && <section><h3>No route found</h3><ul>{shut.map((s) => <li key={s.name}>{s.name}, {many(customersOf(model, [s.name]), "customer")}</li>)}</ul></section>}
      <NotJudged world={world} />
    </>
  );
}
