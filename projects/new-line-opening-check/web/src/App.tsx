import { useMemo, useRef, useState } from "react";
import { count, decisionNote, listed, reason, verdict, whatChanged } from "./note";
import { best, costOf, dates, minutesOf, money, openings, tidy, whyNot, type Wish } from "./plan";
import RouteMap from "./RouteMap";
import { SAMPLE, START_WISH } from "./sample";
import { readSite, writeSite, type List, type Site } from "./site";

type View = "both" | List | "plan";
type State = { site: Site; wish: Wish; planned: boolean };
const KEPT = "line-opening", MAX_TEXT = 200_000;
const RANGE: Record<"day" | "minutes" | "weeks", [string, number, number]> = { day: ["Opening day (days from today)", 0, 730], minutes: ["Line time you allow (person-minutes a shift)", 0, 1000], weeks: ["Weeks to count the cost", 1, 260] };

const sample = (): State => ({ site: readSite(SAMPLE).site!, wish: START_WISH, planned: false });
function start(): State {
  try {
    const k = JSON.parse(sessionStorage.getItem(KEPT) ?? "null"), site = readSite(k.text).site, w = k.wish as Wish;
    const list = (x: unknown) => Array.isArray(x) && x.every((i) => Number.isInteger(i) && i >= 0 && i < site!.fixes.length);
    if (site && (Object.keys(RANGE) as (keyof typeof RANGE)[]).every((r) => w[r] >= RANGE[r][1] && w[r] <= RANGE[r][2]) && list(w.must) && list(w.out)) return { site, wish: w, planned: k.planned === true };
  } catch { /* nothing kept, or damaged: open the sample */ }
  return sample();
}

function Field({ id, value, set }: { id: keyof typeof RANGE; value: number; set: (n: number) => void }) {
  const [typed, setTyped] = useState<string | null>(null), [label, low, high] = RANGE[id];
  const n = Number(typed), bad = typed !== null && (typed.trim() === "" || !Number.isFinite(n) || n < low || n > high || (id !== "minutes" && !Number.isInteger(n)));
  return <label>{label}<input type="number" min={low} max={high} value={typed ?? value} onBlur={() => setTyped(null)}
    onChange={(e) => { setTyped(e.target.value); const v = Number(e.target.value); if (e.target.value.trim() && v >= low && v <= high && (id === "minutes" || Number.isInteger(v))) set(v); }} />
    {bad && <small className="error">Between {low} and {high}{id === "minutes" ? "" : ", a whole number"}. Still counting with {value}.</small>}</label>;
}

export default function App() {
  const [s, setS] = useState<State>(start), [view, setView] = useState<View>("both"), [pick, setPick] = useState<[string, string] | null>(null);
  const [text, setText] = useState<string | null>(null), [problems, setProblems] = useState<string[]>([]), [note, setNote] = useState(false), [copied, setCopied] = useState(""), [said, setSaid] = useState(""), [change, setChange] = useState("");
  const who = useRef<HTMLElement>(null), plans = useRef<HTMLElement>(null), notes = useRef<HTMLElement>(null), own = useRef<HTMLElement>(null);
  const { site, wish } = s;
  const go = (r: typeof who) => setTimeout(() => r.current?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }), 40);
  const keep = (next: State, message = "") => {
    setS(next); setCopied(""); setSaid(message);
    setChange(s.planned && next.planned && next.site.fixes === site.fixes ? whatChanged(next.site, best(site, wish), best(next.site, next.wish), next.wish) : "");
    try { sessionStorage.setItem(KEPT, JSON.stringify({ text: writeSite(next.site), wish: next.wish, planned: next.planned })); } catch { /* the page works without it */ }
  };
  const want = (w: Partial<Wish>, message = "") => keep({ ...s, wish: { ...wish, ...w } }, message);

  const open = useMemo(() => ({ both: openings(site, []), doors: openings(site, [], "doors"), network: openings(site, [], "network") }), [site]);
  const plan = useMemo(() => best(site, wish), [site, wish]);
  const inPlace = plan.ok ? [...plan.keep.filter((i) => site.fixes[i].days <= wish.day), ...plan.stopgaps] : [];
  const other = useMemo(() => (s.planned ? dates(site, wish) : []), [site, wish, s.planned]);
  const shown: View = view === "plan" && !plan.ok ? "both" : view, now = shown === "plan" ? openings(site, inPlace) : open[shown];
  const crossing = open.both.find((o) => o.route.some((w) => w.list === "doors") && o.route.some((w) => w.list === "network") && o.thing === "Signing key" && o.person === "Truck drivers") ?? open.both.find((o) => new Set(o.route.map((w) => w.list)).size === 2) ?? open.both[0];
  const [pp, pt] = pick && site.people.some((p) => p.name === pick[0]) && site.things.includes(pick[1]) ? pick : crossing ? [crossing.person, crossing.thing] : [site.people[0].name, site.things[0]];
  const cleared = site.people.find((p) => p.name === pp)!.cleared.includes(pt);
  const route = now.find((o) => o.person === pp && o.thing === pt) ?? null, today = open.both.find((o) => o.person === pp && o.thing === pt);
  const cutBy = (way: string) => (s.planned ? inPlace.filter((i) => site.fixes[i].closes.includes(way) && !site.fixes[i].keeps.includes(pp)).map((i) => site.fixes[i].name) : []);
  const clear = () => keep({ ...s, site: { ...site, people: site.people.map((p) => (p.name !== pp ? p : { ...p, cleared: cleared ? p.cleared.filter((t) => t !== pt) : [...p.cleared, pt] })) } }, cleared ? `${pp} are no longer cleared for ${pt}. The plan is worked out again.` : `${pp} now count as cleared for ${pt}. The plan is worked out again.`);
  const read = (t: string) => {
    const r = t.length > MAX_TEXT ? { site: null, problems: ["This text is longer than 200,000 characters."] } : readSite(t);
    setProblems(r.problems);
    if (r.site) { keep({ site: r.site, wish: { ...wish, must: [], out: [] }, planned: s.planned }, `Read: ${count(r.site.people.length, "group")}, ${count(r.site.ways.length, "way")} and ${count(r.site.fixes.length, "fix", "fixes")}. All answers below are for this site.`); setPick(null); setView("both"); setText(null); go(who); }
  };
  const flip = (list: "must" | "out", i: number) => { const on = wish[list].includes(i), rest = { must: wish.must.filter((x) => x !== i), out: wish.out.filter((x) => x !== i) }; want(on ? rest : { ...rest, [list]: [...rest[list], i] }, `${on ? "Taken back" : list === "out" ? "Ruled out" : "Insisted on"}: ${site.fixes[i].name}.`); };
  const inPlan = plan.ok ? [...plan.keep, ...plan.stopgaps] : [], left = site.fixes.map((_, i) => i).filter((i) => !inPlan.includes(i));
  const full = decisionNote(site, wish, plan, open.both);
  const next = plan.ok ? <button className="main" onClick={() => { setNote(true); go(notes); }}>Write the decision note</button> : plan.earliest !== null && <button className="main" onClick={() => want({ day: plan.earliest! }, `The opening is moved to day ${plan.earliest}.`)}>Move the opening to day {plan.earliest}</button>;
  const groups = new Set(open.both.map((o) => o.person)).size;

  return <><header><div className="wrap"><b>New line opening check</b><div className="btns">
    <button onClick={() => { setText(text === null ? writeSite(site) : null); setProblems([]); if (text === null) go(own); }}>{text === null ? "Use your own site" : "Close the site text"}</button>
    <button onClick={() => { keep(sample(), "The sample site is back."); setPick(null); setView("both"); setText(null); setProblems([]); setNote(false); }}>Reset sample data</button></div></div></header>
    <main className="wrap">
      <h1>Can the new production line open on day {wish.day}?</h1>
      <p className="lead">For the head of security. The facility security officer (FSO) keeps the door list, the CISO keeps the network list, and each list shows only half of a route. This page reads them as one, finds who can get to things they are not cleared for, and picks what to close without stopping the line. The sample plant is invented.</p>
      {said && <p className="said" role="status">{said}</p>}

      <section className={`verdict ${s.planned && plan.ok ? "yes" : "no"}`}>
        <div>
          {!s.planned ? (open.both.length ? <><h2>Not as it stands. {count(open.both.length, "open route")} to things people are not cleared for.</h2>
            <p>One of them: {crossing.person} to {crossing.thing}{crossing.route.length > 1 && `, by way of ${listed(crossing.route.slice(0, -1).map((w) => w.to))}`}. Nobody cleared them for it.</p>
            <div className="btns"><button className="main" onClick={() => { keep({ ...s, planned: true }); setView("plan"); go(plans); }}>Work out what to close</button><button onClick={() => { setPick([crossing.person, crossing.thing]); setView("both"); go(who); }}>Show me this route</button></div></>
            : <><h2>Nothing is open. Nobody gets to anything they are not cleared for.</h2><p>This holds for the ways in the site text. A door or a cable that is not listed there cannot be seen here.</p></>)
            : <><h2>{verdict(plan, wish)}</h2>
              <p>{plan.ok ? (plan.stopgaps.length ? `${listed(plan.stopgaps.map((i) => site.fixes[i].name))}: needed for ${count(plan.stopgapWeeks, "week")}, until the lasting fix is in place on day ${plan.until}.` : "All fixes can be in place before the opening, if they are ordered in time.") : reason(plan, wish)}{plan.ok && !plan.exact && " The site is too large to try every plan, so a cheaper one may exist."}</p>
              <div className="btns">{next}
                <button onClick={() => go(plans)}>Change the limits</button></div></>}
        </div>
        <dl>{!s.planned || !plan.ok ? <><div><dt>Open routes on the door list alone</dt><dd>{open.doors.length}</dd></div><div><dt>Open routes on the network list alone</dt><dd>{open.network.length}</dd></div><div className="big"><dt>Open routes on both lists together</dt><dd>{open.both.length}</dd></div></>
          : <><div><dt>Open routes on day {wish.day}</dt><dd>{openings(site, inPlace).length} <small>of {open.both.length}</small></dd></div><div><dt>Cost over {count(wish.weeks, "week")}</dt><dd>{money(plan.cost)}</dd></div><div><dt>Line time a shift</dt><dd>{tidy(plan.minutes)} <small>of {tidy(wish.minutes)} min</small></dd></div></>}</dl>
      </section>

      {text !== null && <section ref={own}><h2>Your own site</h2>
        <p>This is the site on the page, as text. Change it or paste your own: people, things to protect, ways and fixes. It stays in this browser tab. The page is not allowed to send anything.</p>
        <label>Site text<textarea rows={16} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></label>
        {problems.length > 0 && <div className="error" role="alert"><b>{problems.length === 1 ? "One thing" : `${problems.length} things`} to correct. The page still shows the last site.</b><ul>{problems.slice(0, 12).map((p, i) => <li key={i}>{p}</li>)}</ul></div>}
        <div className="btns"><button className="main" onClick={() => read(text)}>Check this site</button></div>
        <label>Or open a text file<input type="file" accept=".txt,.csv,text/plain" onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (!f) return; if (f.size > MAX_TEXT) { setProblems(["This file is larger than 200 KB."]); return; } const t = await f.text(); setText(t); read(t); }} /></label></section>}

      <section ref={who}><h2>Who can get to what</h2>
        <div className="tabs" role="group" aria-label="Which list is read">{([["both", "Both lists"], ["doors", "Door list alone"], ["network", "Network list alone"], ...(s.planned && plan.ok ? [["plan", `Day ${wish.day}, with the plan`]] : [])] as [View, string][]).map(([v, l]) => <button key={v} aria-pressed={shown === v} onClick={() => setView(v)}>{l}</button>)}</div>
        <div className="scroll" tabIndex={0} role="region" aria-label="Groups and protected things"><table className="matrix"><thead><tr><th>Group</th>{site.things.map((t) => <th key={t}>{t}</th>)}</tr></thead>
          <tbody>{site.people.map((p) => <tr key={p.name}><th>{p.name}</th>{site.things.map((t) => { const isOpen = now.some((o) => o.person === p.name && o.thing === t), ok = p.cleared.includes(t);
            return <td key={t}><button className={ok ? "ok" : isOpen ? "open" : "shut"} aria-pressed={pp === p.name && pt === t} onClick={() => setPick([p.name, t])}>{ok ? "cleared" : isOpen ? "OPEN" : "no route"}</button></td>; })}</tr>)}</tbody></table></div>
        <p className="small">Press a field to see the route. "No route" means: none by the ways in the lists. "Cleared" means that you allow it. It is not a government clearance.</p>
        <h3>{pp} and {pt}{cleared ? ": cleared" : route ? `: ${count(route.route.length, "step")}` : ""}</h3>
        {cleared ? <p>They are allowed there, so the page does not look for a route.</p> : route ? <ol className="route">{route.route.map((w) => <li key={w.id} className={w.list}><span>{w.list === "doors" ? "Door list" : "Network list"}</span><div><b>{w.name}</b><small>{w.from} to {w.to}{w.needs.length ? `, with ${listed(w.needs)}` : ""}</small>{cutBy(w.id).length > 0 && <small className="cut">Closed on day {wish.day} by: {listed(cutBy(w.id))}</small>}</div></li>)}</ol>
          : <p>{shown === "plan" ? (today ? <>Today there is a route. The plan closes it with: {listed([...new Set(today.route.flatMap((w) => cutBy(w.id)))])}.</> : "There is no route today either.") : today ? `This list alone shows no route. It has only a part of it. Press "Both lists".` : "The two lists together show no route."}</p>}
        <div className="btns"><button onClick={clear}>{cleared ? `Take the clearance for ${pt} away` : `Treat ${pp} as cleared for ${pt}`}</button></div>
        <RouteMap site={site} opening={route} />
      </section>

      <section ref={plans}><h2>What to close</h2>
        <p>The page looks for the cheapest set of fixes that closes each open route, lets people still do their work and stays within your line time.</p>
        <div className="limits"><Field id="day" value={wish.day} set={(day) => want({ day })} /><Field id="minutes" value={wish.minutes} set={(minutes) => want({ minutes })} /><Field id="weeks" value={wish.weeks} set={(weeks) => want({ weeks })} /></div>
        {s.planned && <p className={plan.ok ? "sum" : "sum bad"} role="status"><b>{verdict(plan, wish)}</b>{plan.ok && ` ${money(plan.cost)} over ${count(wish.weeks, "week")}, ${tidy(plan.minutes)} of ${tidy(wish.minutes)} minutes a shift.`}{change && <small>{change}</small>}</p>}
        {!s.planned ? <div className="btns"><button className="main" onClick={() => { keep({ ...s, planned: true }); setView("plan"); }}>Work out what to close</button></div> : <>
          {plan.ok ? (inPlan.length ? <ul className="fixes">{inPlan.map((i) => { const f = site.fixes[i], gap = plan.stopgaps.includes(i), late = f.days > wish.day; return <li key={i} className={gap ? "gap" : ""}><div><b>{f.name}</b><small>{gap ? `Stopgap from day ${wish.day} to day ${plan.until}` : late ? `Order today. In place on day ${f.days}, after the opening` : `Order ${wish.day > f.days ? `by day ${wish.day - f.days}` : "today"}. Takes ${count(f.days, "day")}`}. Owner: {f.owner}.{f.controls && ` Supports ${f.controls}.`}</small></div>
            <span>{money(gap ? f.once + f.weekly * plan.stopgapWeeks : costOf(site, wish, i))}<small>{tidy(minutesOf(site, i))} min a shift</small></span>
            <div className="btns">{wish.must.includes(i) ? <button onClick={() => flip("must", i)}>No longer insist</button> : <button onClick={() => flip("out", i)}>Rule out</button>}</div></li>; })}</ul> : <p>Nothing needs to be closed.</p>) : <><p className="error">{reason(plan, wish)}</p>{next}</>}
          <details><summary>Fixes that are not in the plan, and why ({left.length})</summary><ul className="fixes">{left.map((i) => <li key={i}><div><b>{site.fixes[i].name}</b><small>{whyNot(site, wish, plan, i)}</small></div><span>{money(costOf(site, wish, i))}<small>{tidy(minutesOf(site, i))} min a shift, {count(site.fixes[i].days, "day")}</small></span>
            <div className="btns">{wish.out.includes(i) ? <button onClick={() => flip("out", i)}>Allow again</button> : wish.must.includes(i) ? <button onClick={() => flip("must", i)}>No longer insist</button> : <button onClick={() => flip("must", i)}>Insist on it</button>}</div></li>)}</ul></details>
          {plan.ok && <div className="btns">{next}</div>}
          <h3>What another opening day would change</h3>
          {!plan.exact && <p>This site is too large to compare other days.</p>}
          <div className="scroll" tabIndex={0} role="region" aria-label="Other opening days"><table className="days"><thead><tr><th>Opening</th><th>Answer</th><th>Cost</th><th>Line time</th><th></th></tr></thead><tbody>{other.map(({ day, plan: p }) => <tr key={day} className={day === wish.day ? "here" : ""}><th>Day {day}</th><td>{p.ok ? (p.stopgaps.length ? `${listed(p.stopgaps.map((i) => site.fixes[i].name))} for ${count(p.stopgapWeeks, "week")}` : "No stopgap") : "Cannot open"}</td><td>{p.ok ? money(p.cost) : "-"}</td><td>{p.ok ? `${tidy(p.minutes)} min` : "-"}</td><td>{day === wish.day ? "your day" : <button onClick={() => want({ day }, `The opening is moved to day ${day}.`)}>Open on day {day}</button>}</td></tr>)}</tbody></table></div>
        </>}
      </section>

      {note && s.planned && <section ref={notes}><h2>Decision note</h2><pre>{full}</pre><div className="btns"><button className="main" onClick={() => (navigator.clipboard ? navigator.clipboard.writeText(full).then(() => setCopied("Copied"), () => setCopied("Select the text to copy it")) : setCopied("Select the text to copy it"))}>{copied || "Copy the note"}</button><button onClick={() => setNote(false)}>Close the note</button></div></section>}
      <p className="small">{count(site.people.length, "group")}, {count(site.ways.length, "way")} and {count(site.fixes.length, "fix", "fixes")} on the page; {count(groups, "group")} with an open route. Rules work this out, no AI model. The page knows only the ways that are listed, and it does not decide who is a U.S. person or what is export-controlled.</p>
    </main></>;
}
