import { useEffect, useMemo, useRef, useState } from "react";
import { allAtOnce, feed, judge, makePlan } from "./engine";
import type { Input, Mark, Settings } from "./engine";
import { contactCsv, dayName, deskFor, h, orphans, planText, plural, stamp } from "./io";
import Own from "./Own";
import Rules from "./Rules";
import { NEWS, SETTINGS, repairSync, sample } from "./sample";
import Team from "./Team";

const KEY = "switch-plan-1", DAY = 86_400_000;
interface Work { input: Input; settings: Settings; own: boolean }
/** The Monday of this week, 06:00 UTC. */
const monday = () => { const d = Math.floor(Date.now() / DAY); return (d - ((d + 3) % 7)) * DAY + 6 * 3_600_000; };
const fresh = (): Work => ({ input: sample(monday()), settings: SETTINGS, own: false });
function stored(): Work {
  try {
    const w = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Work | null;
    if (w && (w.own || w.input.now === monday())) { makePlan(judge(w.input, w.settings), w.settings); return w; }
  } catch { /* an unreadable copy is dropped */ }
  return fresh();
}
export function save(name: string, text: string, type = "text/plain") {
  const url = URL.createObjectURL(new Blob([text], { type }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
const work = (w: Work) => { const list = judge(w.input, w.settings); return { list, all: allAtOnce(list, w.settings), plan: makePlan(list, w.settings) }; };

export default function App() {
  const [w, setW] = useState<Work>(stored);
  const [past, setPast] = useState<Work[]>([]);
  const typing = useRef(""), marked = useRef(0);
  const { list, all, plan } = useMemo(() => work(w), [w]);
  const f = useMemo(() => feed(w.input), [w.input]);
  const naive = useMemo(() => (f.stale ? allAtOnce(judge(w.input, w.settings, w.input.now), w.settings).out : 0), [w, f.stale]);
  const biggest = (p = plan) => [...p.waves].sort((a, b) => b.first.length + b.left.length - a.first.length - a.left.length)[0]?.team ?? "";
  const [team, setTeam] = useState(biggest);
  const [diff, setDiff] = useState(""), [paper, setPaper] = useState(false), [copied, setCopied] = useState(""), [round, setRound] = useState(0);
  const detail = useRef<HTMLDivElement>(null), sheet = useRef<HTMLElement>(null);
  useEffect(() => { try { sessionStorage.setItem(KEY, JSON.stringify(w)); } catch { try { sessionStorage.removeItem(KEY); } catch { /* private mode */ } /* too large to keep: an older copy would be wrong */ } }, [w]);

  const left = plan.waves.filter((x) => x.day !== null).reduce((n, x) => n + x.left.length, 0);
  const end = (p: typeof plan) => (p.done === null ? `${plural(p.late.length, "team")} would miss the last day` : `the last team switches on ${dayName(p.done)}`);
  /** Typing in one field is one step for Undo; `field` names it. */
  function change(next: Work, what: string, field = "") {
    const p = work(next).plan;
    const moved = p.waves.flatMap((x) => { const b = plan.waves.find((y) => y.team === x.team); return b && b.day !== x.day ? [`${x.team}: ${b.day === null ? "too late" : dayName(b.day)} → ${x.day === null ? "too late" : dayName(x.day)}`] : []; });
    if (!field || field !== typing.current) setPast((x) => [...x.slice(-29), w]);
    typing.current = field; setW(next); setCopied("");
    setDiff(feed(next.input).stale ? `${what} No team may switch until the sync runs again.` : `${what} ${next.input.people !== w.input.people ? `Now ${end(p)}.` : moved.length ? `Now ${end(p)}. ${moved.join(". ")}.` : `The days stay as they are, and ${end(p)}.`}`);
    if (!p.waves.some((x) => x.team === team)) setTeam(biggest(p));
  }
  const settings = (s: Partial<Settings>, what: string, field = "") => change({ ...w, settings: { ...w.settings, ...s } }, what, field);
  const mark = (id: string, name: string, m?: Mark) => {
    if (Date.now() - marked.current < 500) return; // the second half of a double click would hit the next person in the list
    marked.current = Date.now();
    const marks = { ...w.input.marks }; if (m) marks[id] = m; else delete marks[id]; change({ ...w, input: { ...w.input, marks } }, m === "done" ? `${name} is repaired.` : m ? `${name} gets an exception.` : `${name} is back on the list.`); };
  const undo = () => { const b = past[past.length - 1]; typing.current = ""; setW(b); setPast(past.slice(0, -1)); setRound(round + 1); setDiff("The last change is undone."); if (!b.input.people.some((p) => p.team === team)) setTeam(b.input.people[0].team); };
  const reset = () => { const b = fresh(); typing.current = ""; setPast((x) => [...x.slice(-29), w]); setW(b); setTeam(biggest(work(b).plan)); setPaper(false); setRound(round + 1); setDiff("The sample company is back. Undo brings your last plan back."); };
  const show = (t: string) => { setTeam(t); setTimeout(() => detail.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 40); };

  const span = Math.max(4, w.settings.deadline), wave = plan.waves.find((x) => x.team === team);
  const except = list.filter((x) => x.state === "excepted"), text = paper ? planText(plan, list, f.stale ? stamp(f.last!) : null) : "";
  const hardest = [...all.regions].sort((a, b) => b.needs - b.has - (a.needs - a.has));
  return (
    <main>
      <div className="bar"><strong>Managed laptop switch planner</strong><div className="btns"><button onClick={undo} disabled={!past.length}>Undo</button><button onClick={reset}>Reset sample data</button></div></div>
      <h1>Managed laptops only: who is locked out when you switch it on?</h1>
      <p className="lead">For the head of IT who is about to turn on device trust: staff sign in only from laptops that the MDM manages. The planner compares the staff list, the MDM device list and 30 days of sign-ins. It shows who would be locked out, what to repair first, and which team to switch on which day.</p>
      {f.stale && <section className="alarm" role="alert"><h2>Switch nobody. The device list has stopped.</h2><p>The newest check-in on it is from {stamp(f.last!)}. Counted from today, {plural(naive, "person", "people")} would be locked out, although no laptop has changed. The days below are a draft, counted from that check-in.</p>{!w.own && <button onClick={() => change({ ...w, input: repairSync(w.input) }, "The sync runs again.")}>The sync is repaired</button>}</section>}
      <section className="answer">
        <div><h2>Switched on for everyone on Monday: {plural(all.out, "person", "people")} locked out.</h2>
          <p>{all.hard ? `${plural(all.hard, "account")} must not fail at all: people on call, jobs and emergency accounts. ` : ""}{hardest.filter((r) => r.needs > r.has).map((r) => `${r.region} would need ${h(r.needs)} of help desk and has ${r.has ? h(r.has) : "none"}`).join(". ")}{hardest.some((r) => r.needs > r.has) ? "." : "Each help desk can carry its part."}</p>
          <h2 className={f.stale || plan.done === null ? "wait" : "good"}>{f.stale ? "One team a day: no team starts until the sync runs again." : plan.done === null ? `One team a day: ${plan.late.join(", ")} would miss ${dayName(w.settings.deadline)}.` : `One team a day: done on ${dayName(plan.done)}. ${left ? `${plural(left, "person", "people")} locked out on the way, and the help desk has time for ${left === 1 ? "that one" : "each"}` : "Nobody is locked out"}.`}</h2>
          <div className="btns"><button className="main" onClick={() => { setPaper(true); setCopied(""); setTimeout(() => sheet.current?.scrollIntoView({ behavior: "smooth" }), 40); }}>Write the switch plan</button></div></div>
        <div className="news"><p>What went wrong over the weekend? Press one, and the plan is made again.</p><div className="btns">{NEWS.map((n, k) => { const off = w.own || (k === 0 && f.stale); return <button key={n.text} disabled={off} onClick={() => { const r = n.apply(w.input, w.settings); setRound(round + 1); change({ ...w, input: r.input ?? w.input, settings: r.settings ?? w.settings }, n.short); }}>{n.text}</button>; })}</div>{w.own && <p className="faint">These belong to the sample company.</p>}</div>
      </section>
      <p className={diff ? "diff" : "diff empty"} role="status">{diff}</p>

      <section><h2>{f.stale ? "Draft: the switch, team by team" : "The switch, team by team"}</h2><p>Press a team to see whom to repair and when to switch back.</p>
        <div className="scroll"><table className="plan"><thead><tr><th>Team</th><th>Switch day</th>{Array.from({ length: span + 1 }, (_, d) => <th key={d} className={`d${d % 5 === 0 ? " wk" : ""}`}>{dayName(d).slice(0, 3)}</th>)}<th>Repair first</th><th>Locked out on the day</th></tr></thead>
          <tbody>{plan.waves.map((x) => <tr key={x.team} className={x.team === team ? "sel" : ""}>
            <th scope="row"><button className="name" onClick={() => show(x.team)}>{x.team}</button><span className="small">{plural(x.people, "account")}</span></th>
            <td data-label="Switch day">{x.day === null ? <span className="tag bad">Too late</span> : <b>{dayName(x.day)}</b>}</td>
            {Array.from({ length: span + 1 }, (_, d) => <td key={d} className={`d${d % 5 === 0 ? " wk" : ""}`}>{x.day === d ? <i className="on" /> : x.day !== null && d > x.day ? <i className="after" /> : null}</td>)}
            <td data-label="Repair first">{x.first.length ? `${plural(x.first.length, "account")}${x.hours ? `, ${h(x.hours)}` : ""}` : "nothing"}</td>
            <td data-label="Locked out">{x.day === null ? <span className="small">{x.out} without repairs</span> : x.left.length ? `${x.left.length}, ${h(x.left.length * w.settings.ticketHours)} of help desk` : <span className="tag ok">nobody</span>}</td></tr>)}</tbody></table></div>
        <p className="small">{w.settings.pilot ? `${w.settings.pilot} goes first, because you said so. ` : ""}Repairs share {h(w.settings.fixHours)} a day, and must be done the day before the switch. A laptop in the post leaves three working days before. The help desk gets only people it can help on the day. {plan.searched ? "The planner tries each order of the teams and keeps the one with most people in time, then the earliest end, then the fewest locked out." : "There are too many teams to try each order, so the planner sorts them by the work they need. Choose a team that goes first, and it tries each order."}</p>
      </section>
      <div ref={detail} className="anchor">{wave && <Team key={wave.team} wave={wave} all={list.filter((x) => x.person.team === wave.team)} mark={mark} />}</div>

      {paper && <section ref={sheet} className="anchor"><h2>Switch plan</h2><p className="small">It follows the page as you change it.</p><pre>{text}</pre><div className="btns">
        <button onClick={() => { const done = (ok: boolean) => setCopied(ok ? "Copied." : "The browser refused. Select the text instead."); navigator.clipboard ? navigator.clipboard.writeText(text).then(() => done(true), () => done(false)) : done(false); }}>Copy the plan</button>
        <button onClick={() => save("switch-plan.txt", text)}>Download the plan</button><button onClick={() => save("who-to-contact.csv", contactCsv(plan), "text/csv")}>Download who to contact</button><button onClick={() => setPaper(false)}>Close the plan</button><span role="status">{copied}</span></div></section>}

      {except.length > 0 && <section><h2>Exceptions: {except.length} of {list.length} accounts</h2><p>The auditor will ask who agreed to each, and until when.</p><ul className="people">{except.map((x) => <li key={x.person.id}><span><b>{x.person.name}</b> <span className="small">{x.person.team}, {x.person.kind}</span></span><button onClick={() => mark(x.person.id, x.person.name)}>Withdraw the exception</button></li>)}</ul></section>}
      <Rules key={round} w={w.settings} teams={[...new Set(w.input.people.map((p) => p.team))].sort()} set={settings} />
      <Own load={(input) => { const s = deskFor(input, w.settings), next = { input, settings: s, own: true }; setTeam(biggest(work(next).plan)); setRound(round + 1); change(next, `Your lists are read: ${plural(input.people.length, "account")}, ${plural(input.devices.length, "device")}, ${plural(input.signIns.length, "sign-in")}. ${orphans(input) ? `${plural(orphans(input), "device has", "devices have")} an owner who is not in the people list: check that both lists name people the same way. ` : ""}${input.strangers?.length ? `${plural(input.strangers.length, "account")} in the sign-in log ${input.strangers.length === 1 ? "is" : "are"} not in the people list and left out: ${input.strangers.slice(0, 5).join(", ")}${input.strangers.length > 5 ? " and others" : ""}. Find out who they are before the switch. ` : ""}Set the help desk hours for your regions below.`); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
      <p className="small">The company, its people and its laptops are invented. Lists you paste stay in this browser tab. The planner changes nothing in your sign-in or device system.</p>
    </main>
  );
}
