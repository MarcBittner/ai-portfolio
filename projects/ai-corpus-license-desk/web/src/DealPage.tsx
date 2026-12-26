import { Fragment, useRef, useState } from "react";
import type { Offer } from "./data";
import {
  cellStatus, clearanceOf, evaluate, explainChanges, lotName, solve, usd, USE_LABEL, USES,
  keptShare, type Counter, type Decision, type Lot, type Result, type Status, type Terms, type Use,
} from "./engine";
import { brief, reply } from "./letters";
import { Check, CopyText, NumberField, Scroll } from "./parts";
import { repriced, type Desk } from "./state";

const VERDICT = { sign: "Sign", counter: "Counter", decline: "Decline" } as const;
const CELL: Record<Status, string> = { yes: "Ours", free: "Open to all", ask: "Ask first", no: "Not ours" };

export const usesOf = (t: Terms) => USES.filter((u) => Object.values(t.scope).some((x) => x.includes(u))).map((u) => USE_LABEL[u]).join(", ");
export const Badge = ({ verdict }: { verdict: Decision["verdict"] }) => <span className={`badge ${verdict}`}>{VERDICT[verdict]}</span>;

function Offers({ desk, worth, change }: { desk: Desk; worth: Record<string, Decision>; change: (p: Partial<Desk>) => void }) {
  return (
    <section>
      <h2>Offers waiting for your answer</h2>
      <Scroll>
        <table className="offers">
          <thead><tr><th>Buyer</th><th>Answer</th><th className="num">They offer</th><th className="num">Left for you, as drafted</th></tr></thead>
          <tbody>{desk.offers.map((o) => (
            <tr key={o.id} className={o.id === desk.selected ? "on" : undefined}>
              <td><button className="link" aria-pressed={o.id === desk.selected} onClick={() => change({ selected: o.id })}>{o.buyer}</button><small>{o.kind}. Wants: {usesOf(o.asked)}</small></td>
              <td><Badge verdict={worth[o.id].verdict} /></td>
              <td className="num" data-label="They offer">{usd(o.asked.fee)}</td>
              <td data-label="Left for you, as drafted" className={`num ${worth[o.id].offer.net < 0 ? "bad" : ""}`}>{usd(worth[o.id].offer.net)}</td>
            </tr>))}
          </tbody>
        </table>
      </Scroll>
    </section>
  );
}

function Money({ r, terms }: { r: Result; terms: Terms }) {
  const rows: [string, number, string][] = [
    ["Paid for rights you do not hold", r.notHeld, "The share of the fee for cells marked Not ours or Ask first, split by your rate card. Counted as money to give back."],
    ["Partner's share", r.partnerPaid, "Goes to the co-publisher."],
    ["Clearing permissions", r.clearing, "Finding authors, asking partners, legal review."],
    ["Subscriptions at risk", r.atRisk, terms.keepCopy ? "Your loss estimate, counted beyond the term because the buyer keeps its copy." : "Your loss estimate over the term."],
    ["Set-up", r.setup, "Preparing and delivering the files."],
    ["Other offers shut out", r.shutOut, "An exclusive deal ends the other talks."],
  ];
  return (
    <table className="money">
      <tbody>
        <tr><th scope="row">Fee over {terms.years} {terms.years === 1 ? "year" : "years"}</th><td className="num">{usd(r.fee)}</td></tr>
        {rows.filter(([, n]) => n > 0.5).map(([name, n, why]) => <tr key={name}><th scope="row">{name}<small>{why}</small></th><td className="num bad">{usd(-n)}</td></tr>)}
        <tr className="total"><th scope="row">Left for the society</th><td className={`num ${r.net < 0 ? "bad" : "good"}`}>{usd(r.net)}</td></tr>
        <tr><th scope="row">Your rate card for these terms</th><td className="num">{usd(r.card)}</td></tr>
      </tbody>
    </table>
  );
}

function Rights({ desk, offer, terms, act }: { desk: Desk; offer: Offer; terms: Terms; act: (t: Terms) => void }) {
  const [at, setAt] = useState<{ lot: Lot; use: Use } | null>(null);
  const shown = desk.lots.filter((l) => offer.asked.scope[l.id]?.length || terms.scope[l.id]?.length);
  const others = desk.lots.filter((l) => !shown.includes(l));
  const lot = at && desk.lots.find((l) => l.id === at.lot.id);
  const panel = () => {
    if (!at || !lot) return null;
    const { status, why } = cellStatus(lot, at.use, terms.commercial, desk.rules);
    const uses = terms.scope[lot.id] ?? [];
    const inside = uses.includes(at.use);
    const waiting = terms.clear.includes(lot.id);
    const cost = clearanceOf(lot, [...new Set([...uses, at.use])], terms.commercial, desk.rules);
    const set = (next: Use[], clear = terms.clear) => {
      const scope = { ...terms.scope, [lot.id]: USES.filter((u) => next.includes(u)) };
      if (!scope[lot.id].length) delete scope[lot.id];
      act({ ...terms, scope, clear: clear.filter((id) => scope[id]) });
    };
    return (
      <div className="why" role="status">
        <p><b>{lotName(lot)}: {USE_LABEL[at.use]}</b><br />{why}{status === "ask" && ` Clearing costs ${usd(cost.cost)} and takes up to ${cost.weeks} weeks.`}</p>
        {inside && <button onClick={() => set(uses.filter((u) => u !== at.use))}>Take out of the deal</button>}
        {!inside && <button onClick={() => set([...uses, at.use])}>Put in the deal</button>}
        {status === "ask" && inside && !waiting && <button onClick={() => set(uses, [...terms.clear, lot.id])}>Deliver after permission</button>}
      </div>
    );
  };
  return (
    <div>
      <h3>Which rights are yours to grant</h3>
      <p className="hint">Press a cell to see why, and to take it out or put it in.</p>
      <Scroll>
        <table className="rights">
          <thead><tr><th>Block of articles</th>{USES.map((u) => <th key={u}>{USE_LABEL[u]}</th>)}</tr></thead>
          <tbody>{shown.map((l) => (<Fragment key={l.id}>
            <tr>
              <th scope="row">{l.collection}<small>{l.years}, {l.articles.toLocaleString("en-US")} articles</small></th>
              {USES.map((u) => {
                const { status } = cellStatus(l, u, terms.commercial, desk.rules);
                const inside = terms.scope[l.id]?.includes(u);
                const wanted = offer.asked.scope[l.id]?.includes(u);
                const text = inside ? (status === "ask" && terms.clear.includes(l.id) ? "After permission" : CELL[status]) : wanted ? "Taken out" : "Not asked";
                const on = at?.lot.id === l.id && at.use === u;
                return <td key={u} data-label={USE_LABEL[u]}><button className={`cell ${inside ? status : "out"}${on ? " on" : ""}`} aria-pressed={on} onClick={() => setAt({ lot: l, use: u })}>{text}</button></td>;
              })}
            </tr>
            {at?.lot.id === l.id && <tr className="answer"><td colSpan={5}>{panel()}</td></tr>}
          </Fragment>))}
          </tbody>
        </table>
      </Scroll>
      {others.length > 0 && <p className="hint">Not asked for: {others.map(lotName).join("; ")}.</p>}
    </div>
  );
}

function TermsForm({ terms, deadline, set, setDeadline }: { terms: Terms; deadline: number; set: (t: Partial<Terms>, typedFee?: boolean) => void; setDeadline: (n: number) => void }) {
  const box = (key: keyof Terms, label: string) => <Check label={label} value={terms[key] as boolean} onChange={(v) => set({ [key]: v })} />;
  return (
    <div className="form">
      <NumberField label="Total fee" unit="US dollars" value={terms.fee} min={0} max={1_000_000_000} onChange={(fee) => set({ fee }, true)} />
      <NumberField label="Term" unit="years" value={terms.years} min={1} max={20} onChange={(years) => set({ years })} />
      <NumberField label="Buyer's deadline" unit="weeks" value={deadline} min={0} max={104} onChange={setDeadline} />
      <fieldset><legend>What the buyer gets</legend>
        {box("exclusive", "Exclusive license")}{box("anyModel", "Training covers any later model")}{box("keepCopy", "Keeps the articles after the term")}
        {box("bulk", "Full copy delivered (not only an API)")}{box("figures", "Figures as well as text")}{box("commercial", "Buyer is a commercial company")}
      </fieldset>
      <fieldset><legend>What protects you</legend>
        {box("audit", "Right to audit")}{box("namedHosts", "Outside hosts are named")}{box("usageReports", "Usage reports")}
        {box("corrections", "Retraction feed is applied")}{box("credit", "Answers credit and link the article")}
      </fieldset>
    </div>
  );
}

function Routes({ desk, offer, others, chosen, use }: { desk: Desk; offer: Offer; others: number; chosen?: Terms; use: (t: Terms) => void }) {
  const routes: [string, number][] = [["Sign now", 0], [`Inside the buyer's deadline (${offer.deadlineWeeks} weeks)`, offer.deadlineWeeks], ["Take all the time it needs", 520]];
  const found = routes.filter(([, w], i) => i === 0 || w > routes[i - 1][1]).map(([name, w]) => ({ name, best: solve(offer.asked, desk.lots, desk.rules, w, others) }));
  if (!found.some((f) => f.best)) return <p>There is no counter to make. Each block is either not yours to grant or costs more than it earns.</p>;
  const same = (a: Counter | null, b: Counter | null) => JSON.stringify(a?.terms) === JSON.stringify(b?.terms);
  return (
    <Scroll>
      <table className="routes cards">
        <thead><tr><th>Route</th><th className="num">Left for you</th><th className="num">Fee</th><th className="num">Wait</th><th className="num">Request granted</th></tr></thead>
        <tbody>{found.map(({ name, best }, i) => {
          const twin = i > 0 && same(best, found[i - 1].best);
          const picked = best && JSON.stringify(best.terms) === JSON.stringify(chosen);
          if (!best) return <tr key={name}><th scope="row">{name}</th><td colSpan={4}>Nothing can be granted that soon.</td></tr>;
          if (twin) return <tr key={name}><th scope="row">{name}</th><td colSpan={4}>Same as the row above. More time changes nothing.</td></tr>;
          return (
            <tr key={name} className={picked ? "on" : undefined}>
              <th scope="row">{name}<br /><button className="primary" disabled={!!picked} onClick={() => use(best.terms)}>{picked ? "In use" : "Use this counter"}</button></th>
              <td className="num" data-label="Left for you"><b>{usd(best.result.net)}</b></td><td className="num" data-label="Fee">{usd(best.terms.fee)}</td>
              <td className="num" data-label="Wait">{best.result.weeks} weeks</td><td className="num" data-label="Request granted">{best.kept.toFixed(0)}%</td>
            </tr>);
        })}</tbody>
      </table>
    </Scroll>
  );
}

export function DealPage({ desk, worth, change }: { desk: Desk; worth: Record<string, Decision>; change: (p: Partial<Desk>) => void }) {
  const offer = desk.offers.find((o) => o.id === desk.selected) ?? desk.offers[0];
  return <><Offers desk={desk} worth={worth} change={change} /><Deal key={offer.id} desk={desk} offer={offer} d={worth[offer.id]} change={change} /></>;
}

function Deal({ desk, offer, d, change }: { desk: Desk; offer: Offer; d: Decision; change: (p: Partial<Desk>) => void }) {
  const counter = desk.counters[offer.id];
  const [view, setView] = useState<"offer" | "counter">(counter ? "counter" : "offer");
  const [routes, setRoutes] = useState(!!counter);
  const [note, setNote] = useState("");
  const [paper, setPaper] = useState<"brief" | "reply">("brief");
  const routesAt = useRef<HTMLElement>(null);
  const top = useRef<HTMLElement>(null);
  const { lots, rules } = desk;
  const { others } = d;
  const showing = view === "counter" && counter ? counter : offer.asked;
  const isCounter = showing === counter;
  const r = evaluate(showing, lots, rules, others);

  const setCounter = (t: Terms, say: string) => {
    change({ counters: { ...desk.counters, [offer.id]: t } });
    setView("counter");
    setNote(say);
  };
  const act = (t: Terms) => {
    const next = t.fee === showing.fee ? repriced(offer.asked, t, lots, rules) : t;
    const moved = next.fee !== showing.fee ? ` The fee moves from ${usd(showing.fee)} to ${usd(next.fee)}, at the buyer's own price level.` : "";
    setCounter(next, `${isCounter ? "Counter changed." : "This is now your counter. The offer itself is unchanged."}${moved}`);
  };
  const edit = (part: Partial<Terms>, typedFee = false) => {
    if (isCounter) {
      const t = { ...showing, ...part };
      setCounter(typedFee ? t : repriced(offer.asked, t, lots, rules), "Counter changed.");
      return;
    }
    const { [offer.id]: _, ...rest } = desk.counters;
    change({ offers: desk.offers.map((o) => (o.id === offer.id ? { ...o, asked: { ...o.asked, ...part } } : o)), counters: rest });
    setNote(counter ? "The offer changed, so the old counter is gone." : "");
  };
  const find = () => {
    setRoutes(true);
    setTimeout(() => routesAt.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 0);
  };
  const use = (t: Terms) => {
    setCounter(t, "Counter in use. Rights, money and rules below are for this counter.");
    setTimeout(() => top.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 0);
  };

  const kept = isCounter ? keptShare(offer.asked, showing, lots, rules) : 100;
  const tooLittle = kept < rules.minKept;
  const headline = isCounter
    ? r.stops.length ? `This counter still breaks ${r.stops.length === 1 ? "a rule" : `${r.stops.length} rules`}` : tooLittle ? "This counter breaks no rule, but it grants too little" : "This counter is ready to send"
    : d.verdict === "sign" ? `Sign the ${offer.buyer} offer` : d.verdict === "decline" ? `Decline the ${offer.buyer} offer` : `Do not sign the ${offer.buyer} draft. Counter it.`;
  const tone = isCounter ? (r.stops.length ? "decline" : tooLittle ? "counter" : "sign") : d.verdict;
  const changes = isCounter ? explainChanges(offer.asked, showing, lots, rules, Math.max(offer.deadlineWeeks, r.weeks)) : [];
  const late = isCounter && r.weeks > offer.deadlineWeeks;

  return (
    <>
      <section ref={top} className={`verdict ${tone}`}>
        <h2>{headline}</h2>
        <p className="sums">{isCounter ? "Fee" : "They offer"} <b>{usd(showing.fee)}</b>. Left for you after rights, costs and lost subscriptions: <b className={r.net < 0 ? "bad" : "good"}>{usd(r.net)}</b>.</p>
        {!isCounter && <p>{d.reason}</p>}
        {isCounter && tooLittle && <p>It grants {kept.toFixed(0)}% of what the buyer asked for. Your rules say stop under {rules.minKept}%.</p>}
        {isCounter && <p>The draft would have left {usd(d.offer.net)}.
          {r.breakEven !== null && r.breakEven >= 1 && ` Your minimum of ${usd(rules.minNet)} is still met until the subscription loss is ${r.breakEven.toFixed(1)} times your estimate.`}
          {late && ` One block needs up to ${r.weeks} weeks, which is past the buyer's deadline of ${offer.deadlineWeeks}.`}</p>}
        <div className="row">
          {!isCounter && <button className={d.verdict === "counter" ? "primary" : undefined} onClick={find}>Find the best counter</button>}
          {isCounter && <button onClick={find}>Compare the routes</button>}
          {counter && <button onClick={() => { setView(isCounter ? "offer" : "counter"); setNote(""); }}>{isCounter ? "Show the offer as drafted" : "Show your counter"}</button>}
          <span role="status" className="note">{note}</span>
        </div>
      </section>

      <div className="two">
        <section><Rights desk={desk} offer={offer} terms={showing} act={act} /></section>
        <section><h3>{isCounter ? "What the counter is worth" : "What the offer is worth"}</h3><Money r={r} terms={showing} /></section>
      </div>

      <section>
        <h3>{r.stops.length ? `Why you cannot ${isCounter ? "send" : "sign"} this yet (${r.stops.length})` : "No rule is broken"}</h3>
        {r.stops.length === 0 && <p>The rights are yours, open to all, or will be cleared first, the clauses are safe and the price is on or above your card.</p>}
        <ul className="stops">{r.stops.map((s) => (
          <li key={s.id}><div><b>{s.title}</b><p>{s.why}</p></div>{s.fix && <button onClick={() => act(s.fix!.terms)}>{s.fix.label}</button>}</li>))}
        </ul>
      </section>

      {routes && (
        <section ref={routesAt}>
          <h3>Three ways to answer</h3>
          <p>Each row is the counter that leaves you the most, breaks none of your rules and fits the time given.</p>
          <Routes desk={desk} offer={offer} others={others} chosen={counter} use={use} />
          {!isCounter && d.verdict === "decline" && <p><b>Still advised: decline.</b> {d.reason}</p>}
        </section>
      )}

      {isCounter && (
        <section>
          <h3>What changes against the offer, and why</h3>
          <Scroll><table className="changes"><tbody>{changes.map((c) => <tr key={c.what + c.why}><th scope="row">{c.what}</th><td>{c.why}</td></tr>)}</tbody></table></Scroll>
        </section>
      )}

      {(isCounter || d.verdict !== "counter") && (
        <section>
          <h3>Write it up</h3>
          <div className="row">
            <button aria-pressed={paper === "brief"} onClick={() => setPaper("brief")}>Brief for your chief</button>
            <button aria-pressed={paper === "reply"} onClick={() => setPaper("reply")}>Reply to the buyer</button>
          </div>
          {paper === "brief"
            ? <CopyText name="Brief" text={brief(offer, isCounter ? showing : null, lots, rules, others)} />
            : isCounter && r.stops.length ? <p>The counter still breaks a rule, so there is no letter to send yet.</p>
              : <CopyText name="Reply" text={reply(offer, isCounter ? showing : null, lots, rules, others)} />}
        </section>
      )}

      <section>
        <h3>{isCounter ? "Terms of your counter" : "Terms of the offer"}</h3>
        <p className="hint">{isCounter ? "Change a term and the fee follows at the buyer's own price level. You can also type a fee." : "Correct a term here if the offer says something else. The advice follows."}</p>
        <TermsForm terms={showing} deadline={offer.deadlineWeeks} set={edit}
          setDeadline={(n) => change({ offers: desk.offers.map((o) => (o.id === offer.id ? { ...o, deadlineWeeks: n } : o)) })} />
      </section>
    </>
  );
}
