import { useEffect, useState } from "react";
import { DealForm } from "./DealForm";
import { SKILLS, dropDeal, putDeal, shift } from "./board";
import { dateOf, showDate, weekday } from "./calendar";
import { MAX_CHANGES, sameMove, type Cause, type DealResult, type Result, type Task } from "./engine";
import { Field, Num, once } from "./fields";
import { SAMPLE_ESCALATION } from "./sample";
import type { Board, Skill } from "./types";
import { ANSWERS, CAUSES, SKILL_NAMES, bottleneck, dealName, describe, itemName, letterFacts, usd, when, type Advice, type Shift } from "./view";

export interface Change {
  title: string;
  from: number;
  to: number;
  shifts: Shift[];
}

interface Props {
  board: Board;
  result: Result;
  advice: Advice | null;
  change: Change | null;
  commit: (b: Board, title: string) => void;
  undo: (() => void) | null;
  picked: string | null;
  pick: (id: string) => void;
}

export function Promises({ board, result, advice, change, commit, undo, picked, pick }: Props) {
  const [logging, setLogging] = useState(false);
  const kept = result.deals.filter((d) => d.verdict === "safe").length;
  const penalties = result.deals.filter((d) => d.stage === "signed").reduce((s, d) => s + d.risk, 0);
  const stuck = bottleneck(result);
  const current = result.deals.find((d) => d.id === picked) ?? riskiest(result.deals);
  const order = result.deals.map((d) => d.id);

  return (
    <>
      <section className="head">
        <div>
          <p className="purpose">For the technical lead who gives customers a go-live date in the sales call, and then has to deliver it.</p>
          <h1>{result.deals.length === 0 ? "No customers on the board yet" : kept === result.deals.length ? "Your team can keep every date it was asked for" : `Your team can keep ${kept} of the ${result.deals.length} go-live dates it was asked for`}</h1>
          <p><strong className="money">{usd(result.total)}</strong> at risk: {usd(penalties)} in late penalties, {usd(result.risk - penalties)} in deals that would walk away{result.moveCost > 0 && <>, {usd(result.moveCost)} for the changes you took</>}.
            {stuck && <> The <strong>{stuck.name}</strong> holds up {stuck.count} of {result.deals.length} launches.</>}</p>
          {result.deals.length > 0 && board.fires.length === 0 && board.taken.length === 0 && <p className="start"><strong>Start here:</strong> press <b>Log an escalation</b> to see which promises break when a live customer needs an engineer.</p>}
        </div>
        <div className="controls">
          <button className="alarm" onClick={() => setLogging(!logging)} aria-expanded={logging}>Log an escalation</button>
          <label className="slider">Work runs over by <output>{board.overrunPct}%</output>
            <input type="range" min={0} max={60} step={5} value={board.overrunPct} aria-label="Work runs over by"
              onChange={(e) => commit({ ...board, overrunPct: Number(e.target.value) }, `Work runs over by ${e.target.value}%`)} /></label>
        </div>
      </section>
      {result.warnings.map((w) => <p className="error" key={w}>{w}</p>)}
      {logging && <Escalation close={() => setLogging(false)} full={board.fires.length >= 8} add={(f) => {
        commit({ ...board, fires: [...board.fires, { ...f, id: `f${Date.now()}` }] }, `Escalation at ${f.customer} put on the plan`);
        setLogging(false);
      }} />}
      {board.fires.length > 0 && <ul className="fires">{board.fires.map((f) => (
        <li key={f.id}><span className="tag fire">Escalation</span> <strong>{f.customer}</strong>: {f.what || "no details"}. {f.days} days of {SKILL_NAMES[f.skill].toLowerCase()} work, before anything else.
          <button className="link" onClick={once(() => commit({ ...board, fires: board.fires.filter((x) => x.id !== f.id) }, `Escalation at ${f.customer} closed`))}>Close escalation</button></li>))}</ul>}
      {change && <div className="change" role="status">
        <div><strong>{change.title}.</strong> Money at risk {change.from === change.to ? `stays ${usd(change.to)}` : <>went from {usd(change.from)} to <strong>{usd(change.to)}</strong></>}.
          {change.shifts.length > 0 ? <ul>{change.shifts.map((s) => <li key={s.id} className={s.better ? "better" : "worse"}>{s.better ? "▲ sooner" : "▼ later"} <b>{s.name}</b> {s.from} → {s.to}</li>)}</ul> : " No date moved."}</div>
        {undo && <button onClick={undo}>Undo</button>}
      </div>}

      <div className="columns">
        <div className="main">
          <div className="scroll">
            <table className="promises cards">
              <thead><tr><th><span className="hide">Order</span></th><th>Customer</th><th>They asked for</th><th>You can promise</th><th>Your answer</th><th>What decides the date</th><th className="n">At risk</th></tr></thead>
              <tbody>
                {result.deals.map((d, i) => {
                  const deal = board.deals.find((x) => x.id === d.id)!;
                  return (
                    <tr key={d.id} className={d.id === current?.id ? "on" : ""} onClick={once(() => pick(d.id))}>
                      <td className="order">
                        <button aria-label={`Serve ${d.name} earlier`} disabled={i === 0} onClick={(e) => { e.stopPropagation(); commit(shift(board, order, d.id, -1), `${d.name} moved up`); }}>↑</button>
                        <button aria-label={`Serve ${d.name} later`} disabled={i === order.length - 1} onClick={(e) => { e.stopPropagation(); commit(shift(board, order, d.id, 1), `${d.name} moved down`); }}>↓</button>
                      </td>
                      <td><button className="name" aria-pressed={d.id === current?.id}>{d.name}</button>
                        <small>{deal.stage === "signed" ? "Signed" : `Open, ${deal.chance}% likely`} · {board.markets.find((m) => m.id === deal.market)?.name}</small></td>
                      <td className="date" data-label="They asked for">{showDate(deal.askedDate)}</td>
                      <td className="date" data-label="You can promise"><strong>{when(result, d.safeDay)}</strong>{d.safeDay !== null && d.planDay !== d.safeDay && <small>{when(result, d.planDay)} if nothing slips</small>}</td>
                      <td data-label="Your answer"><span className={`answer ${d.verdict}`}><i>{ANSWERS[d.verdict].mark}</i>{ANSWERS[d.verdict][d.stage]}</span>{!d.risk && d.weeksLate > 0 && deal.stage === "open" && <small>they accept {deal.toleranceWeeks} week{deal.toleranceWeeks === 1 ? "" : "s"} late</small>}</td>
                      <td className="why" data-label="What decides the date">{d.reason}</td>
                      <td className="n" data-label="At risk">{d.risk ? usd(d.risk) : "–"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {current && <Detail key={current.id} board={board} result={result} d={current} commit={commit} />}
        </div>
        <AdvicePanel board={board} advice={advice} commit={commit} />
      </div>
      <WeekPlan board={board} result={result} picked={current?.id ?? null} pick={pick} />
    </>
  );
}

/** The dearest launch that has a date to explain, or the dearest without one. */
const riskiest = (deals: DealResult[]): DealResult | undefined => {
  const dated = deals.filter((d) => d.safeDay !== null);
  return (dated.length ? dated : deals).reduce<DealResult | undefined>((a, d) => (!a || d.risk > a.risk ? d : a), undefined);
};

function Escalation({ add, close, full }: { add: (f: { customer: string; what: string; skill: Skill; days: number }) => void; close: () => void; full: boolean }) {
  const [f, setF] = useState(SAMPLE_ESCALATION as { customer: string; what: string; skill: Skill; days: number });
  return (
    <form className="panel escalation" onSubmit={(e) => { e.preventDefault(); if (f.customer.trim() && !full) add({ ...f, customer: f.customer.trim() }); }}>
      <h2>A live customer needs an engineer now</h2>
      <div className="fields">
        <Field label="Live customer"><input value={f.customer} maxLength={80} required onChange={(e) => setF({ ...f, customer: e.target.value })} /></Field>
        <Field label="Who has to fix it"><select value={f.skill} onChange={(e) => setF({ ...f, skill: e.target.value as Skill })}>{SKILLS.map((s) => <option key={s} value={s}>{SKILL_NAMES[s]}</option>)}</select></Field>
        <Field label="Days of work"><Num label="Days of work" value={f.days} min={1} max={60} onChange={(days) => setF({ ...f, days })} /></Field>
        <label className="field wide"><span>What is wrong</span><input value={f.what} maxLength={120} onChange={(e) => setF({ ...f, what: e.target.value })} /></label>
      </div>
      {full && <p className="error">Eight escalations are open. Close one first.</p>}
      <div className="row"><button className="primary" disabled={full}>Put it on the plan</button><button type="button" onClick={close}>Cancel</button></div>
    </form>
  );
}

function AdvicePanel({ board, advice, commit }: { board: Board; advice: Advice | null; commit: Props["commit"] }) {
  const take = (moves: typeof board.taken, title: string) => commit({ ...board, taken: [...board.taken.filter((m) => m.kind !== "reorder" || !moves.some((x) => x.kind === "reorder")), ...moves] }, title);
  const pack = advice?.pack;
  const idle = advice?.singles.filter((o) => o.net >= 0) ?? [];
  const single = ({ move, cost, net }: Advice["singles"][number]) => (
    <li key={JSON.stringify(move)}>
      <div>{describe(board, move)}<small>{net < 0 ? <><b className="good">Saves {usd(-net)}</b>{cost > 0 && ` after its price of ${usd(cost)}`}</> : net === 0 ? `Saves exactly what it costs: ${usd(cost)}` : <><b className="bad">Costs {usd(net)} more than it saves</b>, price {usd(cost)}</>}</small></div>
      <button onClick={() => take([move], describe(board, move))}>Take</button>
    </li>);
  return (
    <aside className="panel advice">
      <h2>What to change this week</h2>
      {board.taken.length > 0 && <div className="taken"><h3>Changes you took</h3><ul>{board.taken.map((m) => (
        <li key={JSON.stringify(m)}>{describe(board, m)} <button className="link" onClick={once(() => commit({ ...board, taken: board.taken.filter((x) => !sameMove(x, m)) }, `Taken back: ${describe(board, m)}`))}>Take back</button></li>))}</ul></div>}
      {!pack ? <p className="quiet" aria-live="polite">Trying the options…</p> : pack.moves.length ? (
        <div className="pack">
          <p><strong className="money">{usd(pack.before)} → {usd(pack.after)}</strong><br /><small>{pack.finished ? `Best of ${pack.tried} sets of up to ${MAX_CHANGES} changes, with the best order of customers for each` : `Best of the first ${pack.tried} sets of changes. Time ran out before the rest, so there may be a better one`}</small></p>
          <ol>{pack.moves.map((m, i) => <li key={JSON.stringify(m)}>{describe(board, m)}<small>Leave this out and it costs {usd(pack.worth[i])} more</small></li>)}</ol>
          <button className="primary" onClick={() => take(pack.moves, "You took the recommended changes")}>Take these changes</button>
        </div>
      ) : <p>No change on the list lowers the money at risk. {board.taken.length ? "What is left needs a new date, or help from Product." : ""}<small>{pack.tried} sets of changes tried{pack.finished ? "" : " before time ran out"}.</small></p>}
      <label className="check protect"><input type="checkbox" checked={board.protectSigned} onChange={(e) => commit({ ...board, protectSigned: e.target.checked }, e.target.checked ? "Advice may not break signed dates that hold" : "Advice may break signed dates")} />
        <span>Never break a signed date that holds today
          {advice?.unprotected != null && pack && <small>{advice.unprotected < pack.after ? `This rule costs ${usd(pack.after - advice.unprotected)} on today's plan` : "This rule costs nothing on today's plan"}</small>}</span></label>
      {advice && advice.singles.length > 0 && <>
        <h3>Each change on its own</h3>
        <ul className="singles">{advice.singles.filter((o) => o.net < 0).map(single)}</ul>
        {idle.length > 0 && <details><summary>{idle.length} changes that do not pay today</summary><ul className="singles">{idle.map(single)}</ul></details>}</>}
    </aside>
  );
}

const ORDER: Cause[] = ["fire", "other", "product", "capability", "own", "pilot"];

function Detail({ board, result, d, commit }: { board: Board; result: Result; d: DealResult; commit: Props["commit"] }) {
  const [editing, setEditing] = useState(false);
  const deal = board.deals.find((x) => x.id === d.id)!;
  const who = (t: Task) => result.people.find((p) => p.id === t.person)?.name;
  const market = board.markets.find((m) => m.id === deal.market);
  return (
    <section className="panel detail" aria-label={`Details for ${d.name}`}>
      <div className="row between"><h2>{d.name}</h2><div className="row">
        <button onClick={() => setEditing(!editing)}>{editing ? "Close the form" : "Change what they need"}</button>
        <button onClick={once(() => commit(dropDeal(board, d.id), `${d.name} removed`))}>Remove</button></div></div>
      <p className="quiet">{deal.languages.map((l) => itemName(board, `language:${l}`)).join(", ")} · {deal.channels.join(", ")} · {deal.systems.map((s) => itemName(board, `system:${s}`)).join(", ") || "no systems"} · {deal.hosting === "customer-site" ? "on the customer's own servers" : market?.inCountry ? `data stays inside ${market.name}` : "regional hosting"}
        {d.assumed.includes("telephony") && ". Voice needs a telephony connection, so one was added."}</p>
      {editing && <DealForm board={board} start={deal} save="Save changes" onCancel={() => setEditing(false)} onSave={(x) => { commit(putDeal(board, x), `${x.name} changed`); setEditing(false); }} />}
      {d.safeDay !== null ? <>
        <h3>Where the {d.safeDay} working days until go-live go</h3>
        <div className="strip" role="img" aria-label={ORDER.filter((c) => d.causes[c]).map((c) => `${CAUSES[c]}: ${d.causes[c]} days`).join(", ")}>
          {d.chain.map((c, i) => <span key={i} className={`c-${c.cause}`} style={{ flexGrow: c.days }} title={`${c.task.label}${c.cause === "other" ? ` (${dealName(board, c.task.deal!)})` : ""}: ${c.days} days from ${when(result, c.from)}`} />)}
        </div>
        <ul className="legend">{ORDER.filter((c) => d.causes[c]).map((c) => <li key={c}><i className={`c-${c}`} />{CAUSES[c]} <b>{d.causes[c]}</b></li>)}</ul>
        <details><summary>Every step in order</summary><div className="scroll"><table><thead><tr><th>From</th><th>What the days go to</th><th>Who</th><th className="n">Days</th></tr></thead>
          <tbody>{d.chain.map((c, i) => <tr key={i}><td className="date">{when(result, c.from)}</td><td><i className={`dot c-${c.cause}`} />{c.task.label}{c.cause === "other" && ` for ${dealName(board, c.task.deal!)}`}</td><td>{who(c.task) ?? "–"}</td><td className="n">{c.days}</td></tr>)}</tbody></table></div></details>
      </> : <p className="stuck"><strong>There is no date to give.</strong> {d.reason}. No work is booked for this customer until that changes.</p>}
      {d.laterItems.length > 0 && <p>Second release ({d.laterItems.map((i) => itemName(board, i)).join(", ")}): <strong>{when(result, d.secondRelease)}</strong>, planned after all first launches.</p>}
      <Letter board={board} result={result} d={d} commit={commit} />
    </section>
  );
}

function Letter({ board, result, d, commit }: { board: Board; result: Result; d: DealResult; commit: Props["commit"] }) {
  const deal = board.deals.find((x) => x.id === d.id)!;
  const [language, setLanguage] = useState<"en" | "ru">("en");
  const [state, setState] = useState<{ text: string; source: string; label: string; note: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const facts = JSON.stringify(letterFacts(board, result, d, deal, language));
  // A letter written for an older plan would carry the wrong date.
  useEffect(() => setState(null), [facts]);
  const write = async () => {
    setBusy(true);
    setError("");
    try {
      const r = await fetch("/api/letter", { method: "POST", headers: { "content-type": "application/json" }, body: facts });
      if (!r.ok) throw new Error();
      setState(await r.json());
    } catch {
      setError("The letter could not be written: the server did not answer. The plan is safe in this browser. Try again.");
    }
    setBusy(false);
  };
  return (
    <div className="letter">
      <div className="row"><h3>Reply to the customer</h3>
        <select aria-label="Language of the reply" value={language} onChange={(e) => setLanguage(e.target.value as "en" | "ru")}><option value="en">English</option><option value="ru">Russian</option></select>
        <button className="primary" disabled={busy} onClick={write}>{busy ? "Writing…" : "Write the reply"}</button>
        {d.safeDay !== null && d.verdict !== "safe" && <button onClick={() => commit(putDeal(board, { ...deal, askedDate: dateOf(result.start, d.safeDay!) }), `${d.name} accepted ${when(result, d.safeDay)}`)}>They accepted {when(result, d.safeDay)}</button>}</div>
      {error && <p className="error" role="alert">{error}</p>}
      {state && <><p className="source"><span className={`tag ${state.source}`}>{state.source === "model" ? `Written by a model (${state.label})` : "Standard letter, no model"}</span> {state.note}. Nothing is sent.</p><pre>{state.text}</pre></>}
    </div>
  );
}

const DAY = 9;

function WeekPlan({ board, result, picked, pick }: { board: Board; result: Result; picked: string | null; pick: (id: string) => void }) {
  const last = Math.max(30, ...result.tasks.map((t) => (t.person ? t.end : 0)));
  const weeks = Math.ceil((last + weekday(result.start)) / 5);
  const offset = weekday(result.start);
  const runs = (t: Task) => t.on.reduce<[number, number][]>((r, d) => {
    const top = r[r.length - 1];
    // A weekend or a day off inside a task does not split its block.
    if (top && (top[1] === d || !result.tasks.some((x) => x.person === t.person && x !== t && x.on.some((y) => y >= top[1] && y < d)))) top[1] = d + 1;
    else r.push([d, d + 1]);
    return r;
  }, []);
  return (
    <section className="panel plan">
      <h2>Who is booked, week by week</h2>
      <p className="quiet"><span className="key"><i className="dot k-on" />selected customer</span><span className="key"><i className="dot k-off" />other customers</span><span className="key"><i className="dot k-fire" />escalation</span>Press a block to select its customer. The steps are listed under that customer. Percentages are for the next 30 working days.</p>
      <div className="scroll"><div className="lanes" style={{ width: `calc(var(--who) + ${weeks * 5 * DAY}px)` }}>
        <div className="lane axis"><span />{Array.from({ length: weeks }, (_, w) => <b key={w} style={{ left: `calc(var(--who) + ${w * 5 * DAY}px)` }}>{w % 2 === 0 ? showDate(dateOf(result.start, w * 5 - offset)).replace(/ \d{4}$/, "") : ""}</b>)}</div>
        {result.people.map((p) => (
          <div className="lane" key={p.id}>
            <span className="who">{p.name}<small>{p.available ? `${Math.round((p.booked / p.available) * 100)}% booked` : "not working in the next 30 days"}</small></span>
            {result.tasks.filter((t) => t.person === p.id).flatMap((t) => runs(t).map(([a, b]) => {
              const customer = t.deal ? dealName(board, t.deal) : "";
              const text = t.kind === "fire" ? t.label : `${customer}: ${t.label}`;
              return <button key={`${t.index}-${a}`} className={t.kind === "fire" ? "k-fire" : t.deal === picked ? "k-on" : "k-off"} tabIndex={-1}
                style={{ left: `calc(var(--who) + ${(a + offset) * DAY}px)`, width: (b - a) * DAY - 2 }} title={`${text}, ${when(result, a)}, ${t.days} days of work`} onClick={() => t.deal && pick(t.deal)}>{(b - a) * DAY > 60 ? (t.kind === "fire" ? "Escalation" : t.cap ? t.label : customer) : ""}</button>;
            }))}
          </div>))}
      </div></div>
    </section>
  );
}
