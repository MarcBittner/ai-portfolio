import { useEffect, useMemo, useRef, useState } from "react";
import DealView from "./DealView";
import { ASSUMPTIONS, MAX_CAPACITY, biggestFirst, plan, standing, wayIn } from "./engine";
import type { Assumptions, Deal, State } from "./engine";
import { fresh, parseDeals, usd, weekPlan } from "./io";
import { CAPACITY, sampleDeals } from "./sample";

interface Work { deals: Deal[]; capacity: number; rules: Assumptions }
const KEY = "deal-planner-1";
const first = (): Work => ({ deals: sampleDeals(), capacity: CAPACITY, rules: ASSUMPTIONS });

function stored(): Work {
  try {
    const w = JSON.parse(localStorage.getItem(KEY) ?? "null") as Work | null;
    if (w?.deals?.length && w.capacity > 0 && w.rules) { plan(w.deals, w.capacity, w.rules); return w; }
  } catch { /* an unreadable copy is dropped */ }
  return first();
}

export const STATES: Record<State | "in", [string, string]> = {
  in: ["Go", "ok"], open: ["Rep runs the play", "calm"], redraw: ["Redraw first", "bad"], date: ["Move the start", "warn"],
  late: ["Too late to help", "calm"], nolift: ["No case yet", "calm"],
};

export function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

export default function App() {
  const [work, setWork] = useState<Work>(stored);
  const [past, setPast] = useState<Work[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [diff, setDiff] = useState("");
  const [cap, setCap] = useState(String(work.capacity));
  const [capError, setCapError] = useState("");
  const [own, setOwn] = useState("");
  const [ownNote, setOwnNote] = useState<[string, boolean]>(["", false]);
  const typing = useRef("");
  const top = useRef<HTMLElement>(null);
  const detail = useRef<HTMLDivElement>(null);
  const { deals, capacity, rules } = work;

  const p = useMemo(() => plan(deals, capacity, rules), [deals, capacity, rules]);
  const big = useMemo(() => biggestFirst(deals, capacity, rules), [deals, capacity, rules]);
  const rows = useMemo(() => {
    const rank = { in: 0, redraw: 1, date: 2, open: 3, nolift: 4, late: 5 };
    return deals.map((d) => {
      const s = standing(d, rules);
      const state = p.chosen.includes(d.id) ? "in" as const : s.state;
      return { d, s, state, way: state === "in" ? undefined : wayIn(deals, d.id, capacity, rules)[0] };
    }).sort((x, y) => rank[x.state] - rank[y.state]
      || (x.state === "in" ? p.chosen.indexOf(x.d.id) - p.chosen.indexOf(y.d.id) : y.d.value - x.d.value));
  }, [deals, capacity, rules, p]);

  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(work)); } catch { /* private mode */ } }, [work]);

  /** Typing in one field counts as one change for Undo; `field` names it. */
  function change(next: Partial<Work>, what: string, field = "") {
    const w = { ...work, ...next };
    const after = plan(w.deals, w.capacity, w.rules);
    const name = (id: string) => (w.deals.find((d) => d.id === id) ?? deals.find((d) => d.id === id))!.name;
    const came = after.chosen.filter((x) => !p.chosen.includes(x)).map(name);
    const went = p.chosen.filter((x) => !after.chosen.includes(x)).map(name);
    if (!field || field !== typing.current) setPast((x) => [...x.slice(-19), work]);
    typing.current = field;
    setWork(w);
    setDiff(`${what}. ${came.length ? `Into the plan: ${came.join("; ")}. ` : ""}${went.length ? `Out of the plan: ${went.join("; ")}. ` : ""}${!came.length && !went.length ? "The same deals stay in. " : ""}The plan now adds ${usd(after.worth)} a year.`);
  }
  const show = (id: string) => { setOpen(id); setTimeout(() => detail.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 30); };
  const undo = () => {
    typing.current = "";
    const w = past[past.length - 1];
    setPast(past.slice(0, -1)); setWork(w); setCap(String(w.capacity)); setCapError(""); setDiff("The last change is undone.");
    if (!w.deals.some((d) => d.id === open)) setOpen(null);
  };
  const setCapacity = (text: string) => {
    setCap(text);
    const n = Number(text);
    if (!text.trim() || !Number.isInteger(n * 2) || n < 0.5 || n > MAX_CAPACITY) { setCapError(`Enter 0.5 to ${MAX_CAPACITY} hours, in steps of half an hour. The plan still uses ${capacity}.`); return; }
    setCapError("");
    if (n !== capacity) change({ capacity: n }, `${n} specialist hours a week`, "capacity");
  };
  const load = (add: boolean) => {
    try {
      const got = parseDeals(own);
      const stamp = Date.now().toString(36);
      const mine = got.deals.map((d) => ({ ...d, id: `${d.id}-${stamp}` }));
      const news = add ? fresh(deals, mine) : mine;
      if (!news.length) throw new Error("These deals are already in the list. Nothing was added.");
      const known = mine.length - news.length;
      const next = add ? [...deals, ...news] : news;
      if (next.length > 40) throw new Error("At most 40 deals at a time.");
      change({ deals: next }, `${news.length} ${news.length === 1 ? "deal" : "deals"} loaded`);
      setOpen(null);
      setOwnNote([`${news.length} loaded. ${known ? `${known} already in the list. ` : ""}${got.problems.slice(0, 6).join(" ")}`, got.problems.length > 0]);
    } catch (e) { setOwnNote([(e as Error).message, true]); }
  };
  const blank = () => {
    const id = `new-${Date.now().toString(36)}`;
    change({ deals: [...deals, { id, name: "New deal", region: "Region", market: "US", value: 200_000, now: 20, helped: 30, hours: 4, decision: 4, start: 8, sponsor: false, risk: false, dated: false,
      flow: [{ id: "s1", label: "First contact", channel: "sms", direction: "out", by: "system", job: "notify", consent: true, disclosed: true, person: true, fallback: true }] }] }, "New deal added");
    show(id);
  };

  const now = rows.filter((r) => p.weeks[r.d.id]?.[1]);
  const blocked = rows.filter((r) => r.state === "redraw");
  const lastWeek = Math.max(4, ...deals.map((d) => Math.min(d.decision, 8)), ...Object.values(p.weeks).flatMap((w) => Object.keys(w).map(Number)));
  const weeks = Array.from({ length: Math.min(lastWeek, 12) }, (_, i) => i + 1);
  const asked = deals.reduce((s, d) => s + d.hours, 0);
  const current = deals.find((d) => d.id === open);

  return (
    <main>
      <header>
        <div className="bar"><b>Bank agent deal planner</b>
          <span className="btns"><button onClick={undo} disabled={!past.length}>Undo</button>
            <button onClick={() => { setPast((x) => [...x.slice(-19), work]); typing.current = ""; setWork(first()); setCap(String(CAPACITY)); setCapError(""); setOpen(null); setOwn(""); setOwnNote(["", false]); setDiff("The sample deals are back. Undo brings your list back."); }}>Reset sample data</button></span></div>
        <h1>Which bank deals get the specialist this week?</h1>
        <p className="lead">For the lead who supports regional sales on AI agents in financial services. The regions ask for {asked} hours, you
          have {capacity} a week. The planner checks each agent design for what a bank's risk team would stop, then spends the hours where they
          still change the outcome.</p>
      </header>

      <section className="answer">
        <div>
          <h2>{now.length ? <>This week: {now.map((r) => `${r.d.name} (${p.weeks[r.d.id][1]} h)`).join("; ")}</> : "No deal earns specialist hours this week"}</h2>
          {blocked.length > 0 ? <p><b>{blocked.length} {blocked.length === 1 ? "deal is" : "deals are"} drawn in a way a risk team would stop</b>, worth {usd(blocked.reduce((s, r) => s + r.d.value, 0))} a
            year. The largest is {blocked[0].d.name}. Until the design changes, help there is wasted.</p>
            : <p>No design in the list has a stop. The hours decide now.</p>}
          <div className="btns">
            {blocked.length > 0 && <button className="main" onClick={() => show(blocked[0].d.id)}>Open the largest blocked deal</button>}
            <button className={blocked.length ? "" : "main"} onClick={() => save("specialist-plan.md", weekPlan(deals, capacity, rules))}>Download the plan</button>
          </div>
        </div>
        <dl className="compare">
          <div className="win"><dt>This plan adds</dt><dd>{usd(p.worth)}</dd><dd className="small">expected contract value a year</dd></div>
          <div><dt>Biggest deal first adds</dt><dd>{usd(big.worth)}</dd><dd className="small">and spends {big.wasted} hours on deals where help changes nothing</dd></div>
        </dl>
      </section>

      <p className={`diff ${diff ? "" : "empty"}`} role="status" aria-live="polite">{diff}</p>

      <section ref={top}>
        <div className="bar"><h2>The plan by week</h2>
          <label className="inline">Specialist hours a week <input inputMode="decimal" value={cap} onChange={(e) => setCapacity(e.target.value)} onBlur={() => { typing.current = ""; }} /></label></div>
        {capError && <p className="error" role="alert">{capError}</p>}
        <p className="small">Hours must land before the week of the decision. Press a deal to see its design and what would change the answer.</p>
        <div className="scroll" tabIndex={0} role="region" aria-label="Plan by week"><table className="plan">
          <thead><tr><th>Deal</th><th>Answer</th>{weeks.map((w) => <th key={w} className="wk">{w === 1 ? "This week" : `Week ${w}`}</th>)}<th>Help adds a year</th><th>What decides it</th></tr></thead>
          <tbody>{rows.map(({ d, s, state, way }) => (
            <tr key={d.id} className={d.id === open ? "sel" : ""}>
              <th scope="row"><button className="name" onClick={() => show(d.id)}>{d.name}</button><span className="small">{d.region}, {usd(d.value)} a year, asks {d.hours} h</span></th>
              <td data-label="Answer"><span className={`tag ${STATES[state][1]}`}>{STATES[state][0]}</span></td>
              {weeks.map((w) => <td key={w} data-label={w === 1 ? "This week" : `Week ${w}`} className={`wk ${w === d.decision ? "due" : ""} ${p.weeks[d.id]?.[w] || w === d.decision ? "" : "none"}`}>{p.weeks[d.id]?.[w] ? <span className="hours">{p.weeks[d.id][w]} h</span> : w === d.decision ? <span className="small">decision</span> : ""}</td>)}
              <td className="num" data-label="Help adds a year">{state === "in" || s.worth ? usd(s.worth) : "$0"}</td>
              <td className="why" data-label="What decides it">{state === "in" ? `Decision in week ${d.decision}` : state === "late" ? "Decided this week, help would land too late" : state === "redraw" ? s.stops.map((f) => f.title).join("; ")
                : state === "date" ? `Paperwork takes ${s.lead} weeks, start promised for week ${d.start}` : state === "nolift" ? "The ask shows no gain backed by facts" : way ? `Would get in: ${way.text[0].toLowerCase()}${way.text.slice(1)}` : "No single change gets it in"}</td>
            </tr>))}</tbody>
        </table></div>
        <button onClick={blank} disabled={deals.length >= 40}>Add a deal</button>
      </section>

      <div ref={detail} className="anchor">
        {current && <DealView key={current.id} deal={current} deals={deals} capacity={capacity} rules={rules} diff={diff}
          inPlan={p.chosen.includes(current.id)} onClose={() => { setOpen(null); top.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }}
          onChange={(d, what, field) => change({ deals: deals.map((x) => (x.id === d.id ? d : x)) }, what, field && `${d.id} ${field}`)}
          onLeave={() => { typing.current = ""; }}
          onCapacity={(more) => { setCap(String(capacity + more)); change({ capacity: capacity + more }, `${capacity + more} specialist hours a week`); }}
          onDelete={() => { setOpen(null); change({ deals: deals.filter((x) => x.id !== current.id) }, `${current.name} removed`); }} />}
      </div>

      <div className="two">
        <section>
          <h2>Lead times you count on</h2>
          <p className="small">These decide whether a promised start can hold. They are planning figures, set your own.</p>
          {([["consent", "Weeks to collect consent"], ["register", "Weeks to register a US text sender"], ["template", "Weeks to approve a WhatsApp template"], ["app", "Weeks to add approval to a bank app"]] as const).map(([k, label]) => (
            <label key={k}>{label}<select value={rules[k]} onChange={(e) => change({ rules: { ...rules, [k]: Number(e.target.value) } }, `${label}: ${e.target.value}`)}>
              {Array.from({ length: 27 }, (_, i) => <option key={i}>{i}</option>)}</select></label>))}
          <h3>How a deal is valued</h3>
          <p>Contract value a year × (win chance with help − without) × confirmed facts ÷ 3. The facts are a named sponsor with budget, a meeting
            held with the bank's risk team, and the decision date in writing. A design with a stop adds nothing until it is redrawn.</p>
        </section>
        <section>
          <h2>Use your own deals</h2>
          <p className="small">Paste CSV. The flow lists the steps: channel, out or in, who, job, then flags. Separate steps with a semicolon. Nothing leaves your browser here.</p>
          <label>Deals as CSV<textarea rows={6} value={own} onChange={(e) => setOwn(e.target.value)} placeholder={'name,region,market,value,now,helped,hours,decision,start,sponsor,risk,dated,flow\nSmall lender,US West,US,250000,20,35,5,4,8,yes,no,yes,voice out ai talk; web in system pay_page'} /></label>
          <details><summary>Words the flow understands</summary><p className="small">Channels: sms, rcs, whatsapp, voice, email, app, web. Who: ai, person, system. Jobs: notify, marketing, talk,
            account_data, card, pay_page, login, approve_payment, change_terms. Flags: consent (the customer agreed), disclosed (the AI says it is one), person (a person can take over), fallback (a second channel for RCS). Markets: US, UK, EU, Other.</p></details>
          <div className="btns"><button onClick={() => load(true)} disabled={!own.trim()}>Add to the list</button><button onClick={() => load(false)} disabled={!own.trim()}>Replace the list</button></div>
          {ownNote[0] && <p className={ownNote[1] ? "error" : "small"} role="status">{ownNote[0]}</p>}
        </section>
      </div>
      <footer className="small">All deals and figures are invented. The design checks are a simple reading of public rules, not legal advice. For the market
        "Other" only the house rules and the card rule are checked.</footer>
    </main>
  );
}
