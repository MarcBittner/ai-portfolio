import { useEffect, useMemo, useRef, useState } from "react";
import { download } from "./download";
import type { Data } from "./engine/parse";
import { pendingAmendments, roomIf, type Deal, type Kind, type Money, type Plan, type Question } from "./engine/plan";
import { decisionLog } from "./log";

const KIND: Record<Kind, string> = {
  agreement: "", orders: "Purchase order only", paper: "Contract record only", sell: "Customer contract", held: "Held back", skip: "Not loaded",
};
const fusionDocument = (d: Deal) =>
  d.kind !== "agreement" ? KIND[d.kind]
    : `${d.legs.length > 1 ? `${d.legs.length} × ` : ""}${d.legs[0].docType === "BPA" ? "Blanket agreement" : "Contract agreement"}`;
const openQuestions = (d: Deal) => d.questions.filter((q) => !q.answer).length;

type Props = {
  data: Data; plan: Plan; money: Money; bulk: string[]; answer: (key: string, value: string) => void;
  next: { label: string; go: () => void }; toDetail: boolean; acceptAll: () => void; sign: (key: string) => void; unsign: (key: string) => void;
};

export function Decide(p: Props) {
  const { plan, money } = p;
  const deals = useMemo(() => [...plan.deals].sort((a, b) =>
    Number(b.questions.length > 0) - Number(a.questions.length > 0) || b.twice - a.twice), [plan]);
  const [picked, pick] = useState(() => deals.find(openQuestions)?.id ?? deals[0]?.id);
  const detail = useRef<HTMLDivElement>(null), list = useRef<HTMLElement>(null);
  const showDetail = () => requestAnimationFrame(() => detail.current?.scrollIntoView({ behavior: "smooth" }));
  useEffect(() => { if (p.toDetail) showDetail(); }, []);
  const deal = deals.find((d) => d.id === picked) ?? deals[0];
  if (!deal) return <p className="empty">The extracts hold no contracts, agreements or orders. Add rows under <b>Extracts</b>.</p>;
  const open = (id: string) => {
    pick(id);
    const top = detail.current?.getBoundingClientRect().top ?? 0;
    if (top < 0 || top > window.innerHeight / 2) showDetail();
  };

  return (
    <div className="split">
      <section ref={list}>
        <div className="bar">
          <h2>{deals.length} {deals.length === 1 ? "deal" : "deals"} in the extracts</h2>
          <div>
            {plan.undecided > 0 && <button onClick={p.acceptAll}>Accept all open proposals</button>}
            <button onClick={() => download("decision-log.csv", decisionLog(plan, p.bulk))}>Download decision log</button>
          </div>
        </div>
        <div className="scroll">
          <table className="register cards">
            <thead><tr><th>Deal</th><th className="n">Signed contract</th><th className="n">Old agreement</th><th>Fusion document</th><th className="n">Load with</th><th>Decision</th></tr></thead>
            <tbody>
              {deals.map((d) => (
                <tr key={d.id} className={d === deal ? "on" : ""} onClick={() => open(d.id)}>
                  <td><button className="link" aria-pressed={d === deal} onClick={(e) => { e.stopPropagation(); open(d.id); }}>{d.title}</button><small>{d.supplier}</small></td>
                  <td className="n" data-label="Signed contract">{d.contract ? <>{d.contract.status !== "SIGNED" ? d.contract.status.toLowerCase() : d.signed === null ? "no amount" : money(d.signed)}<small>{d.contract.no}</small></> : <span className="none">none</span>}</td>
                  <td className="n" data-label="Old agreement">{d.agreements.length ? <>{money(d.oldLimit)}<small>{d.agreements.map((a) => a.no).join(" + ")}</small></> : <span className="none">none</span>}</td>
                  <td data-label="Fusion document"><span className={`doc ${d.kind}`}>{fusionDocument(d)}</span></td>
                  <td className="n" data-label="Load with">{d.legs.length ? money(d.legs.reduce((t, l) => t + l.limit, 0)) : ""}</td>
                  <td data-label="Decision">{openQuestions(d) ? <b className="todo">{openQuestions(d)} open</b> : d.questions.length ? "decided" : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <div ref={detail}>
        <Detail {...p} deal={deal} key={deal.id} />
        <button className="narrow" onClick={() => list.current?.scrollIntoView({ behavior: "smooth" })}>Back to the list of deals</button>
      </div>
    </div>
  );
}

function Detail({ deal: d, data, plan, money, next, answer, sign, unsign }: Props & { deal: Deal }) {
  const c = d.contract;
  const recorded = plan.choices.signedNow.filter((k) => c && k.startsWith(`${c.no}|`));
  return (
    <section className="detail" aria-label={`Deal ${d.id}`}>
      <h2>{d.title}<small>{d.supplier}, {d.id}</small></h2>
      <p>{d.why}</p>
      {d.questions.map((q) => <Ask key={q.key} q={q} money={money} pick={(v) => answer(q.key, v)}
        room={(v) => roomIf(data, plan.choices, d, q.key, v)} />)}

      {d.questions.length > 0 && !openQuestions(d) && <p><button className="primary" onClick={next.go}>{next.label}</button></p>}

      {d.legs.length > 0 && (
        <div className="scroll">
          <table className="calc">
            <caption>How the amount to load is worked out</caption>
            {d.legs.length > 1 && <thead><tr><td /><th className="n">Deal</th>{d.legs.map((l) => <th className="n" key={l.number}>{l.number}</th>)}</tr></thead>}
            <tbody>
              <Sum label={d.signed !== null && d.cap === d.signed ? "Signed amount" : "Old agreement limit"} total={money(d.cap)} legs={d.legs.map(() => "")} />
              <Sum label="less already released" total={`− ${money(d.released)}`} legs={d.legs.map(() => "")} />
              <Sum strong label="Left to spend" total={money(d.room)} legs={d.legs.map((l) => money(l.room))} />
              <Sum label="plus open orders that move" total={`+ ${money(d.open)}`} legs={d.legs.map((l) => `+ ${money(l.open)}`)} />
              <Sum strong label="Load the agreement with" total={money(d.room + d.open)} legs={d.legs.map((l) => money(l.limit))} />
            </tbody>
          </table>
          <p className="hint">{d.open ? "Moved orders draw on the new agreement again. Without adding them, buyers would lose that amount." : "No open orders move, so nothing draws on the new agreement at the start."}</p>
        </div>
      )}
      {(d.toInvoice > 0 || d.stays > 0) && (
        <ul className="stay">
          {d.toInvoice > 0 && <li>{money(d.toInvoice)} was received and not invoiced. Invoice it in the old system before cutover.</li>}
          {d.stays > 0 && <li>{money(d.stays)} of open orders stay in the old system.</li>}
        </ul>
      )}

      {(d.docChoice || d.terms || d.notes.length > 0 || c && pendingAmendments(c, plan.choices.signedNow).length > 0 || recorded.length > 0) && <dl className="facts">
        {d.docChoice && <div><dt>Fusion document</dt><dd>
          <select aria-label="Fusion document" value={plan.choices.answers[`doc:${d.id}`] ?? "BPA"} onChange={(e) => answer(`doc:${d.id}`, e.target.value)}>
            <option value="BPA">Blanket agreement, with prices</option>
            <option value="CPA">Contract agreement, amount only</option>
          </select></dd></div>}
        {d.terms && d.loadsContract && <div><dt>Contract terms</dt><dd>{d.terms}</dd></div>}
        {c && d.kind !== "skip" && pendingAmendments(c, plan.choices.signedNow).map((a) => (
          <div key={a.no}><dt>Amendment {a.no}</dt><dd>{money(a.change)}, not signed. <button onClick={() => sign(`${c.no}|${a.no}`)}>Record amendment {a.no} as signed</button></dd></div>
        ))}
        {recorded.map((k) => <div key={k}><dt>Amendment {k.split("|")[1]}</dt><dd>Recorded as signed here. <button onClick={() => unsign(k)}>Undo</button></dd></div>)}
        {d.notes.map((n) => <div key={n}><dt>Note</dt><dd>{n}</dd></div>)}
      </dl>}
    </section>
  );
}

function Sum({ label, total, legs, strong }: { label: string; total: string; legs: string[]; strong?: boolean }) {
  return <tr className={strong ? "strong" : ""}><th>{label}</th><td className="n">{total}</td>{legs.length > 1 && legs.map((l, i) => <td className="n" key={i}>{l}</td>)}</tr>;
}

function Ask({ q, money, pick, room }: { q: Question; money: Money; pick: (v: string) => void; room: (v: string) => number }) {
  return (
    <fieldset className={q.answer ? "ask done" : "ask"}>
      <legend>{q.title}</legend>
      <ul>{q.facts.map((f) => <li key={f}>{f}</li>)}</ul>
      <div className="options">
        {q.options.map((o) => (
          <button key={o.value} aria-pressed={q.answer === o.value} onClick={() => pick(o.value)}>
            <b>{o.label}</b>
            {/^(match|value):/.test(q.key) && <span>Leaves {money(room(o.value))} to spend</span>}
            {o.effect && <span>{o.effect}</span>}
            {q.proposal === o.value && <em>Proposed</em>}
          </button>
        ))}
      </div>
    </fieldset>
  );
}
