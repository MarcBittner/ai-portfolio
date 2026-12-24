import { useState } from "react";
import type { Edit } from "./App";
import { Badge, NumberField } from "./parts";
import type { Answer, Plan, PlanRow, Review } from "./types";
import { faults, usd } from "./view";

export function Board({ review, answer, edit }: { review: Review; answer: Answer; edit: Edit }) {
  const [shown, setShown] = useState(2);
  const plan = answer.plans[shown];
  const [asked, , advised] = answer.plans;
  const main = asked.gpus[0];
  const live = review.products.filter((p) => p.stage === "live").length;
  const gpuEdit = (i: number, nodes: number) => edit(`${review.gpus[i].id} nodes ${review.gpus[i].nodes} → ${nodes}`,
    (r) => ({ ...r, gpus: r.gpus.map((g, j) => (j === i ? { ...g, nodes } : g)) }));
  const limit = (key: "review_hours" | "outside_spend", label: string) => (n: number) =>
    edit(`${label} ${review.limits[key].toLocaleString("en-US")} → ${n.toLocaleString("en-US")}`, (r) => ({ ...r, limits: { ...r.limits, [key]: n } }));
  const worth = (name: string) => answer.worth.filter((w) => w.limit === name)
    .map((w) => `${w.label}: ${w.worth ? `saves ${usd(w.worth)} a week${review.gpus.some((g) => g.id === name) ? ", before the cost of the node" : ""}` : "saves nothing"}`).join(". ");

  return (
    <>
      <section className="lead">
        <h1>{review.products.length} AI {review.products.length === 1 ? "product asks" : "products ask"} for {main.used} {main.id} GPUs. You have {main.have}.</h1>
        <p>For whoever runs AI engineering at a bank: decide which model, number format and GPU count each product gets this week,
          and which savings its own tests refuse.</p>
        {answer.problem ? (
          <div className="note bad"><div><p><b>{answer.problem.text}</b> What would fix it:</p>
            <ul>{answer.problem.cures.map((c) => <li key={c}>{c}</li>)}</ul></div></div>
        ) : (
          <p>The advised plan fits. It runs {live} live {live === 1 ? "product" : "products"} and starts {advised.started} of {advised.launches} launches,
            and nothing serves on a test it has not passed. It costs {usd(advised.cost!)} a week: {usd(advised.spend!)} outside
            spend and {usd(advised.delay!)} from launches that wait.</p>
        )}
        <p><b>Start here:</b> press <b>Shrink everything</b> to see what the smallest setups would break. Then open a product to see its proof.</p>
      </section>

      <section aria-label="Three ways to answer">
        <div className="plans">
          {answer.plans.map((p, i) => <PlanCard key={p.name} plan={p} on={i === shown} pick={() => setShown(i)} />)}
        </div>
      </section>

      <section>
        <h2>Limits this week</h2>
        <div className="fields">
          {review.gpus.map((g, i) => (
            <NumberField key={g.id} label={`${g.id} nodes, ${g.per_node} GPUs each`} value={g.nodes} hint={worth(g.id)} onSave={(n) => gpuEdit(i, n)} />
          ))}
          <NumberField label="Review hours" value={review.limits.review_hours} hint={worth("hours")} onSave={limit("review_hours", "Review hours")} />
          <NumberField label="Outside spend, $ a week" value={review.limits.outside_spend} step={1000} hint={worth("spend")} onSave={limit("outside_spend", "Outside spend")} />
        </div>
      </section>

      <section>
        <h2>{plan.name}, product by product</h2>
        <div className="rows">
          {review.products.map((p) => {
            const row: PlanRow | undefined = shown === 2 ? answer.advice.find((a) => a.id === p.id) : plan.rows.find((r) => r.id === p.id);
            const a = shown === 2 ? answer.advice.find((x) => x.id === p.id) : undefined;
            const need = answer.setups[p.id][0].size?.gpus ?? 0;
            return (
              <article key={p.id} className="row">
                <div className="who">
                  <a href={`#/product/${encodeURIComponent(p.id)}`}>{p.name}</a>
                  <small>{p.owner}, {p.stage === "live" ? "live" : "launch"}, risk tier {p.tier}</small>
                </div>
                <dl>
                  <div><dt>Asked</dt><dd>{p.asked.count}</dd></div>
                  <div><dt>Peak needs</dt><dd>{need || "n/a"}</dd></div>
                  <div><dt>Plan</dt><dd>{row ? (row.gpus || 0) : "n/a"}</dd></div>
                </dl>
                <div className="what">
                  {row ? <>
                    <p>{a && <b>{a.action}{a.held ? " (held)" : ""}. </b>}{a?.place === "wait" ? "" : <>{row.choice}. </>}<Badge status={row.status} /></p>
                    <p className="why">{row.why}</p>
                    {a?.blocked && <p className="why blocked"><b>Smaller, but blocked:</b> {a.blocked}</p>}
                  </> : <p className="why">No plan, so no decision.</p>}
                </div>
              </article>
            );
          })}
        </div>
        <p className="foot">GPU counts are {main.id} unless the setup names another type.</p>
      </section>

      {answer.tests_next.length > 0 && (
        <section>
          <h2>Tests worth running next</h2>
          <p className="why">Not counted in the plan. Each figure is what the plan would save if that test passed.</p>
          <ul className="tests">
            {answer.tests_next.map((t) => (
              <li key={t.product + t.setup}>
                <a href={`#/product/${encodeURIComponent(t.product)}`}>{t.name}</a>: {t.label}. {t.reason}.{" "}
                <b>{t.worth ? `Worth ${usd(t.worth)} a week.` : "Worth nothing this week."}</b>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

function PlanCard({ plan, on, pick }: { plan: Plan; on: boolean; pick: () => void }) {
  const advised = plan.cost !== null;
  return (
    <button className={`plan ${on ? "on" : ""}`} aria-pressed={on} onClick={pick}>
      <b>{plan.name}</b>
      <span className="sub">{plan.note}</span>
      <span className="line">{plan.gpus.map((g) => `${g.used} of ${g.have} ${g.id}`).join(", ")}</span>
      <span className={`line ${plan.over.length || (!plan.ok && !plan.rows.length) ? "bad" : "good"}`}>{plan.over.length ? `✕ ${plan.over.join(", ")}` : plan.ok || plan.rows.length ? "✓ Fits the GPUs" : "✕ No plan"}</span>
      {advised
        ? <span className="line good">✓ Every test holds, {plan.hours} of {plan.hours_have} review hours</span>
        : plan.rows.length > 0 && <span className={`line ${plan.faults.length ? "bad" : "good"}`}>{plan.faults.length ? `✕ Of ${plan.rows.length} products: ${faults(plan.rows.map((r) => r.status))}` : "✓ Every test holds"}</span>}
    </button>
  );
}
