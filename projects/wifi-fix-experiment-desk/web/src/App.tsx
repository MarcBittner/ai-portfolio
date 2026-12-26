import { useEffect, useMemo, useRef, useState } from "react";
import Detail from "./Detail";
import { DAY, decide } from "./engine";
import type { Decision, Plan } from "./engine";
import { LABEL, day, days, endOf, note, pts, why } from "./io";
import Own from "./Own";
import Release from "./Release";
import { sample } from "./sample";
import type { Experiment } from "./sample";

const KEY = "fix-desk-1";
interface Work { now: number; tests: Experiment[]; signed: string[] }
const fresh = (): Work => { const now = Math.floor(Date.now() / DAY) * DAY; return { now, tests: sample(now), signed: [] }; };

/** The sample log is made again from its end date; only the visitor's changes and own logs are kept, in this tab. */
function stored(): Work {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as { now: number; edits: Record<string, Pick<Experiment, "plan" | "release">>; own: Experiment[]; signed: string[] } | null;
    if (s && Date.now() - s.now < 2 * DAY) {
      const tests = [...sample(s.now).map((x) => ({ ...x, ...s.edits[x.id] })), ...s.own];
      tests.forEach((x) => why(decide(x.log, x.plan, endOf(x.log)), x.plan));
      return { now: s.now, tests, signed: s.signed };
    }
  } catch { /* an unreadable copy is dropped */ }
  return fresh();
}

const STYLE: Record<Decision["call"], string> = { ship: "ok", part: "ok", stop: "bad", wait: "calm", repair: "warn" };
export const Tag = ({ d }: { d: Decision }) => <span className={`tag ${STYLE[d.call]}`}>{LABEL[d.call]}</span>;

export function save(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

/** The range on a fixed scale of minus 15 to plus 15 points. */
export function Span({ low, high, value, need }: { low: number; high: number; value: number; need: number }) {
  const x = (v: number) => 4 + ((Math.max(-0.15, Math.min(0.15, v)) + 0.15) / 0.3) * 192;
  return (
    <svg className="span" viewBox="0 0 200 26" role="img" aria-label={`${pts(value)} points, range ${pts(low)} to ${pts(high)}`}>
      <rect x={x(need)} y="2" width={196 - x(need)} height="22" fill="#dff1e8" />
      <line x1={x(0)} x2={x(0)} y1="0" y2="26" stroke="#7b8a8a" />
      <line x1={x(low)} x2={x(high)} y1="13" y2="13" stroke="#17414a" strokeWidth="4" strokeLinecap="round" />
      <circle cx={x(value)} cy="13" r="5" fill="#17414a" stroke="#fff" strokeWidth="1.5" />
    </svg>
  );
}

export const judgeAll = (tests: Experiment[]) => tests.map((x) => ({ x, d: decide(x.log, x.plan, endOf(x.log)) }));
const names = (l: { x: Experiment }[]) => l.map(({ x }) => x.name).join(", ");

export default function App() {
  const [work, setWork] = useState<Work>(stored);
  const [open, setOpen] = useState("");
  const [diff, setDiff] = useState("");
  const [wait, setWait] = useState(String(work.tests[0]?.plan.window ?? 7));
  const [memo, setMemo] = useState(false);
  const [copied, setCopied] = useState("");
  const detail = useRef<HTMLDivElement>(null), memoAt = useRef<HTMLElement>(null);
  const list = useMemo(() => judgeAll(work.tests), [work.tests]);
  const windowDays = work.tests[0]?.plan.window ?? 7;
  const signed = work.signed.filter((id) => list.some(({ x, d }) => x.id === id && (d.call === "ship" || d.call === "part")));

  useEffect(() => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify({ now: work.now, signed: work.signed, own: work.tests.filter((x) => x.own),
        edits: Object.fromEntries(work.tests.filter((x) => !x.own).map((x) => [x.id, { plan: x.plan, release: x.release }])) }));
    } catch { /* private mode, or an own log too large to keep */ }
  }, [work]);

  function change(tests: Experiment[], what: string) {
    const after = judgeAll(tests);
    const moved = after.flatMap(({ x, d }) => { const b = list.find((l) => l.x.id === x.id); return b && b.d.call !== d.call ? [`${x.name}: ${LABEL[b.d.call]} → ${LABEL[d.call]}`] : []; });
    setDiff(`${what} ${moved.length ? `${moved.join(". ")}.` : "No call changes."}`);
    const same = (id: string) => tests.find((x) => x.id === id)?.plan === work.tests.find((x) => x.id === id)?.plan;
    setWork({ ...work, tests, signed: work.signed.filter(same) });
  }
  const setPlan = (id: string, plan: Partial<Plan>, what: string) => change(work.tests.map((x) => (x.id === id ? { ...x, plan: { ...x.plan, ...plan } } : x)), what);
  const waitDays = (text: string) => {
    setWait(text);
    const n = Number(text);
    if (!/^\d+$/.test(text) || n < 1 || n > 14 || n === windowDays) return;
    change(work.tests.map((x) => ({ ...x, plan: { ...x.plan, window: n } })), `A home now counts as fixed after ${days(n)} without a call.`);
  };
  const show = (id: string) => { setOpen(id); setTimeout(() => detail.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 40); };
  const reset = () => { const w = fresh(); setWork(w); setOpen(""); setDiff("The sample data is back."); setWait("7"); setMemo(false); };

  const wins = list.filter(({ d }) => d.dashboard.says === "ship");
  const go = list.filter(({ d }) => d.call === "ship" || d.call === "part");
  const fooled = [...wins].sort((a, b) => Number(b.d.reason === "delayed") - Number(a.d.reason === "delayed")).find(({ d }) => d.call !== "ship" && d.call !== "part");
  const current = list.find(({ x }) => x.id === open);
  const waitBad = !/^\d+$/.test(wait) || Number(wait) < 1 || Number(wait) > 14;
  const text = memo ? note(list, signed) : "";

  return (
    <main>
      <div className="bar"><strong className="brand">WiFi fix experiment desk</strong><button onClick={reset}>Reset sample data</button></div>
      <h1>Which WiFi fix tests ship this week, and which stop?</h1>
      <p className="lead">For the manager of a team that tests ways to fix home WiFi without a support call. The app reports a win when the subscriber taps "fixed". This desk waits to see who calls again.</p>

      <section className="answer">
        <div>
          <h2>The app's own numbers would ship {wins.length} of {list.length} tests. {go.length ? `${go.length === 1 ? "One is" : `${go.length} are`} ready.` : "None is ready."}</h2>
          <p>{go.length ? <><b>Ship:</b> {go.map(({ x, d }) => `${x.name}${d.keepOut.length ? `, not at ${d.keepOut.join(", ")}` : ""}`).join("; ")}. </> : null}
            {(["stop", "repair", "wait"] as const).map((c) => { const l = list.filter(({ d }) => d.call === c); return l.length ? <span key={c}><b>{LABEL[c]}:</b> {names(l)}. </span> : null; })}</p>
          <div className="btns">
            {fooled && <button className="main" onClick={() => show(fooled.x.id)}>Open the win that is not one</button>}
            <button onClick={() => { setMemo(true); setCopied(""); setTimeout(() => memoAt.current?.scrollIntoView({ behavior: "smooth" }), 40); }}>Write the Monday note</button>
          </div>
        </div>
        <div className="rule">
          <label htmlFor="wait">A home counts as fixed after this many days without a call</label>
          <div className="btns"><input id="wait" inputMode="numeric" value={wait} onChange={(e) => waitDays(e.target.value)} />
            <button onClick={() => waitDays("1")}>1 day</button><button onClick={() => waitDays("7")}>7 days</button></div>
          {waitBad ? <p role="alert">Enter 1 to 14 days. Still using {days(windowDays)}.</p> : <p className="faint">Try 1 day: a call on day 3 is then forgiven, and a bad test passes.</p>}
        </div>
      </section>
      <p className={diff ? "diff" : "diff empty"} role="status">{diff}</p>

      <section>
        <h2>The tests, log up to {day(Math.max(...work.tests.map((x) => endOf(x.log))))}</h2>
        <div className="scroll"><table className="tests stack">
          <thead><tr><th>Test</th><th>Taps "fixed", points</th><th>Stays fixed, points</th><th>Call</th><th>Why</th></tr></thead>
          <tbody>{list.map(({ x, d }) => (
            <tr key={x.id} className={x.id === open ? "sel" : ""}>
              <th scope="row"><button className="name" onClick={() => show(x.id)}>{x.name}</button><span className="small">{x.people.join(", ")}</span></th>
              <td data-label='Taps "fixed"'><span><b>{pts(d.dashboard.gain)}</b> <span className="small">{d.dashboard.says === "ship" ? "looks like a win" : d.dashboard.says === "stop" ? "looks like a loss" : "no difference"}</span></span></td>
              <td data-label="Stays fixed">{d.call === "repair" || d.reason === "young" ? <span className="small">{d.call === "repair" ? "not to be trusted yet" : "too early"}</span> : <span><b>{pts((d.rest ?? d.judged).gain)}</b>{d.rest && <span className="small"> without {d.keepOut.join(", ")}</span>}<Span {...(d.rest ?? d.judged).range} need={x.plan.minGain} /></span>}</td>
              <td data-label="Call"><Tag d={d} /></td>
              <td className="why">{why(d, x.plan)}</td>
            </tr>))}</tbody>
        </table></div>
        <p className="small">Points compare the new version with the old one. The bar is the likely range, on a scale of −15 to +15 points. The line is zero, and the green part is a gain large enough to ship. A test ships when its whole bar is above zero and it reaches the green.</p>
      </section>

      <div ref={detail} className="anchor">
        {current && <>
          <Detail key={current.x.id} x={current.x} d={current.d} setPlan={(p, what) => setPlan(current.x.id, p, what)} close={() => setOpen("")}
            remove={current.x.own ? () => { setWork({ ...work, tests: work.tests.filter((t) => t.id !== current.x.id) }); setOpen(""); setDiff(`${current.x.name} is removed.`); } : undefined} />
          {(current.d.call === "ship" || current.d.call === "part") && <Release key={`${current.x.id}r`} x={current.x} d={current.d} signed={signed.includes(current.x.id)}
            set={(release) => setWork({ ...work, tests: work.tests.map((t) => (t.id === current.x.id ? { ...t, release } : t)), signed: work.signed.filter((s) => s !== current.x.id) })}
            sign={() => setWork({ ...work, signed: [...signed, current.x.id] })} />}
        </>}
      </div>

      {memo && <section ref={memoAt} className="anchor">
        <h2>Monday note</h2>
        <p className="small">For the product manager and the team. It follows the calls above as they change.</p>
        <pre className="reply">{text}</pre>
        <div className="btns"><button onClick={() => { const done = (ok: boolean) => setCopied(ok ? "Copied." : "The browser refused. Select the text instead."); navigator.clipboard ? navigator.clipboard.writeText(text).then(() => done(true), () => done(false)) : done(false); }}>Copy the note</button>
          <button onClick={() => save("monday-note.md", text, "text/markdown")}>Download the note</button><button onClick={() => setMemo(false)}>Close the note</button> <span role="status">{copied}</span></div>
      </section>}

      <Own windowDays={windowDays} count={work.tests.filter((x) => x.own).length} add={(x) => { change([...work.tests, x], `${x.name} is added.`); show(x.id); }} />
      <p className="small">All tests, providers, people and homes in the sample are invented. A log you paste stays in this browser tab.</p>
    </main>
  );
}
