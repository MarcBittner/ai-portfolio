import { useMemo } from "react";
import { RULES } from "./data";
import { Badge } from "./DealPage";
import { AGREEMENTS, AGREEMENT_LABEL, usd, USE_LABEL, USES, type Decision, type Held, type HouseRules } from "./engine";
import { Check, NumberField, Pick, Scroll } from "./parts";
import { worthOf, type Desk } from "./state";

const HELD: readonly (readonly [Held, string])[] = [["yes", "Yes"], ["ask", "Ask first"], ["no", "No"]];
const best = (d: Decision) => (d.verdict === "sign" ? d.offer.net : d.verdict === "counter" ? d.counter!.result.net : null);

export function RulesPage({ desk, worth, change }: { desk: Desk; worth: Record<string, Decision>; change: (p: Partial<Desk>) => void }) {
  const r = desk.rules;
  const start = useMemo(() => worthOf({ ...desk, rules: RULES }), [desk.offers, desk.lots]);
  const set = (part: Partial<HouseRules>) => change({ rules: { ...r, ...part }, counters: {} });
  const num = <K extends "rates" | "uplift" | "loss">(group: K, key: keyof HouseRules[K] & string, label: string, max: number, min = 0) =>
    <NumberField key={key} label={label} value={r[group][key] as number} min={min} max={max} onChange={(n) => set({ [group]: { ...r[group], [key]: n } })} />;
  const must = (key: keyof HouseRules["require"], label: string) => <Check label={label} value={r.require[key]} onChange={(v) => set({ require: { ...r.require, [key]: v } })} />;
  const cost = (label: string, c: HouseRules["partner"], put: (c: HouseRules["partner"]) => void) => (
    <tr key={label}><th scope="row">{label}</th>
      <td data-label="Fixed cost, $"><NumberField bare label={`Fixed cost, ${label}`} value={c.flat} min={0} max={10_000_000} onChange={(flat) => put({ ...c, flat })} /></td>
      <td data-label="Per article, $"><NumberField bare label={`Cost per article, ${label}`} value={c.perArticle} min={0} max={10_000} onChange={(perArticle) => put({ ...c, perArticle })} /></td>
      <td data-label="Weeks"><NumberField bare label={`Weeks, ${label}`} value={c.weeks} min={0} max={520} onChange={(weeks) => put({ ...c, weeks })} /></td></tr>
  );
  return (
    <>
      <section className="effect">
        <h2>What these rules do to your offers</h2>
        <Scroll><table>
          <thead><tr><th>Buyer</th><th>With the starting rules</th><th>With your rules now</th></tr></thead>
          <tbody>{desk.offers.map((o) => {
            const show = (d: Decision) => <><Badge verdict={d.verdict} /> {best(d) === null ? "" : `leaves ${usd(best(d)!)}`}</>;
            const now = worth[o.id];
            const moved = now.verdict !== start[o.id].verdict || best(now) !== best(start[o.id]);
            return <tr key={o.id} className={moved ? "on" : undefined}><th scope="row">{o.buyer}</th><td>{show(start[o.id])}</td><td>{show(now)}{moved && now.verdict !== "sign" ? <small>{now.reason}</small> : null}</td></tr>;
          })}</tbody>
        </table></Scroll>
      </section>
      <section>
        <h3>Does the author agreement let you grant this use?</h3>
        <p>These are cautious starting answers. Ask your counsel, then set your own. A change clears your counters.</p>
        <Scroll><table className="matrix cards">
          <thead><tr><th>Author agreement</th>{USES.map((u) => <th key={u}>{USE_LABEL[u]}</th>)}</tr></thead>
          <tbody>{AGREEMENTS.map((a) => <tr key={a}><th scope="row">{AGREEMENT_LABEL[a]}</th>{USES.map((u) => (
            <td key={u} data-label={USE_LABEL[u]}><Pick label={`${AGREEMENT_LABEL[a]}: ${USE_LABEL[u]}`} value={r.matrix[a][u]} options={HELD}
              onChange={(v) => set({ matrix: { ...r.matrix, [a]: { ...r.matrix[a], [u]: v } } })} /></td>))}</tr>)}
          </tbody>
        </table></Scroll>
      </section>
      <section>
        <h3>Rate card, US dollars per article</h3>
        <div className="grid">
          {num("rates", "research", "Internal research, per year", 1000)}{num("rates", "rag", "RAG access, per year", 1000)}
          {num("rates", "training", "Model training, once", 1000)}{num("rates", "resale", "Resale downstream, per year", 1000)}
          {num("rates", "delivery", "Delivery of open articles, per year", 1000)}
        </div>
        <h3>Price multipliers for wider terms</h3>
        <div className="grid">
          {num("uplift", "exclusive", "Exclusive", 100, 1)}{num("uplift", "anyModel", "Any later model", 100, 1)}
          {num("uplift", "keepCopy", "Keeps the articles", 100, 1)}{num("uplift", "figures", "With figures", 100, 1)}
        </div>
      </section>
      <section>
        <h3>Subscriptions you expect to lose, percent a year</h3>
        <p>These are guesses until you have usage data. When a buyer has several uses, the largest one counts.</p>
        <div className="grid">
          {num("loss", "ragLinked", "RAG access with credit and links", 100)}{num("loss", "ragOpen", "RAG access without links", 100)}
          {num("loss", "training", "Model training", 100)}{num("loss", "resale", "Resale downstream", 100)}{num("loss", "research", "Internal research", 100)}
          <NumberField label="Years of loss when the buyer keeps the articles" value={r.keepYears} min={1} max={50} onChange={(keepYears) => set({ keepYears })} />
        </div>
      </section>
      <section>
        <h3>When to stop</h3>
        <div className="grid">
          <NumberField label="Least a deal must leave, US dollars" value={r.minNet} min={0} max={100_000_000} onChange={(minNet) => set({ minNet })} />
          <NumberField label="Least of the request a counter must grant, percent" value={r.minKept} min={0} max={100} onChange={(minKept) => set({ minKept })} />
          <NumberField label="Set-up cost of a deal, US dollars" value={r.setup} min={0} max={100_000_000} onChange={(setup) => set({ setup })} />
        </div>
        <h3>Clauses a deal must have</h3>
        <div className="checks">
          {must("nonExclusive", "Never exclusive")}{must("namedModel", "Training for one named model only")}{must("deleteCopy", "Articles deleted at the end")}
          {must("secureCopy", "Audit and named hosts for a full copy")}{must("usageReports", "Usage reports for RAG and resale")}{must("corrections", "Retraction feed for RAG and resale")}
        </div>
      </section>
      <section>
        <h3>What it takes to clear a missing right</h3>
        <Scroll><table className="cards">
          <thead><tr><th>Whom you ask</th><th>Fixed cost, $</th><th>Per article, $</th><th>Weeks</th></tr></thead>
          <tbody>
            {AGREEMENTS.filter((a) => a !== "none").map((a) => cost(AGREEMENT_LABEL[a], r.clearance[a], (c) => set({ clearance: { ...r.clearance, [a]: c } })))}
            {cost("Co-publisher", r.partner, (partner) => set({ partner }))}
          </tbody>
        </table></Scroll>
      </section>
    </>
  );
}
