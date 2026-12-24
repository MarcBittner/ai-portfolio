import { useState } from "react";
import type { Edit } from "./App";
import { readCompare, type CompareResult } from "./compare";
import { show } from "./days";
import { workFor, type Finding } from "./evidence";
import { HORIZON, type GatePlan, type Plan } from "./plan";
import { sampleCompare } from "./sample";
import { CAUSE, hours, money, percent, plural } from "./text";
import type { Change, Data, Point } from "./types";

interface Cause { finding: Finding; points: string[]; tests: string[] }
const SHOWN = 12;

function causesOf(g: GatePlan): Cause[] {
  const all = new Map<string, Cause>();
  for (const id of g.judged.needed) {
    const f = g.judged.findings.get(id)![0];
    if (!f) continue;
    const perPart = f.kind === "never" || f.kind === "failed" || f.kind === "zero" || f.kind === "noReadings";
    const key = perPart ? f.kind : `${f.kind} ${f.group}`;
    const c = all.get(key) ?? { finding: f, points: [], tests: [] };
    c.points.push(id);
    all.set(key, c);
  }
  for (const c of all.values()) c.tests = g.judged.tests.filter((t) => t.gaps.some((x) => c.points.includes(x))).map((t) => t.test.id);
  return [...all.values()].sort((a, b) => b.points.length - a.points.length);
}

const findingsOf = (g: GatePlan, id: string) => g.judged.findings.get(id) ?? [];

export function GateView({ data, plan, gate: g, edit }: { data: Data; plan: Plan; gate: GatePlan; edit: Edit }) {
  const [reading, setReading] = useState("");
  const [filter, setFilter] = useState<"gaps" | "none" | "all">("gaps");
  const [checking, setChecking] = useState("");
  const [every, setEvery] = useState(false);
  const [stored, setStored] = useState("");
  const storedOpen = findingsOf(g, stored);
  const j = g.judged, causes = causesOf(g), ready = j.tests.filter((t) => t.ready).length;
  const change = data.changes.find((c) => c.gate === g.gate.id && c.id === reading && !c.compare);
  const inTests = (p: Point) => j.needed.has(p.id), open = (p: Point) => j.findings.get(p.id)!.length > 0;
  const listed = [...j.points.values()].filter((p) => filter === "all" || (filter === "gaps" ? inTests(p) && open(p) : !inTests(p)));
  const work = workFor(data, j, j.needed).items;
  const here = plan.people.filter((p) => p.at === g.gate.id);

  return (
    <section className="panel" id="gate" aria-label={g.gate.name}>
      <h2>{g.gate.name}</h2>
      <p>{percent(j.reported)} of {j.points.size} points are signed as a pass, but {ready} of {plural(j.tests.length, "test")} can run on that evidence.</p>

      <h3>What the percentage hides</h3>
      {!causes.length && <p>Nothing that matters for this gate. {j.notNeeded.length > 0 && `${plural(j.notNeeded.length, "open point")} (${j.notNeeded.join(", ")}) ${j.notNeeded.length === 1 ? "is" : "are"} in no test. Finish them after the gate.`}</p>}
      <ul className="causes">
        {causes.map(({ finding: f, points, tests }) => {
          const c = f.kind === "changed" ? data.changes.find((x) => x.gate === g.gate.id && x.id === f.group) : undefined;
          return (
            <li key={`${f.kind} ${f.group}`}>
              <span className="count">{points.length}<small>{points.length === 1 ? "point" : "points"}</small></span>
              <div>
                <b>{CAUSE[f.kind].title}{c && `: ${c.id}`}</b>
                {c ? <p>{c.what}, on {c.on}, {show(c.madeOn)}. {c.compare
                  ? `The compare is on file. ${plural(c.touched.length, "point")} touched. Only those must be checked again.`
                  : `The record names ${plural(c.touched.length, "point")}${c.touched.length ? ` (${c.touched.join(", ")})` : ""}, but no compare proves the rest was left alone. So every earlier check behind ${c.on} is void.`}</p>
                  : <p>{points.length === 1 ? `${points[0]}. ` : ""}{f.text}</p>}
                <p className="fix">{c?.compare ? "Check these points again." : CAUSE[f.kind].fix} It holds up {tests.join(", ")}.</p>
                {c && !c.compare && reading !== c.id && <button onClick={() => setReading(c.id)}>Read the compare</button>}
                {change && c?.id === change.id && <CompareForm data={data} change={change} edit={edit} close={() => setReading("")} />}
              </div>
            </li>
          );
        })}
      </ul>

      <h3>Tests, in order</h3>
      <div className="scroll"><table>
        <thead><tr><th>Test</th><th>What it proves</th><th className="n">Hours</th><th className="n">Points</th><th>Today</th></tr></thead>
        <tbody>{j.tests.map((t) => (
          <tr key={t.test.id}>
            <td><code>{t.test.id}</code></td><td>{t.test.name}</td><td className="n">{t.test.hours}</td><td className="n">{t.needs.length}</td>
            <td className={t.ready ? "ok" : "bad"}>{t.ready ? "Can run" : [t.gaps.length ? `${plural(t.gaps.length, "point")} not proven` : "", t.waitsFor.length ? `waits for ${t.waitsFor.join(", ")}` : ""].filter(Boolean).join(", ")}</td>
          </tr>))}</tbody>
      </table></div>

      <h3>The choice</h3>
      <div className="scroll"><table>
        <thead><tr><th>Option</th><th className="n">Extra cost</th><th>Why</th></tr></thead>
        <tbody>
          {g.options.map((o) => {
            const chosen = o.mode === g.mode || (o.mode === "work" && g.mode === "go");
            return (
              <tr key={o.mode} className={chosen ? "chosen" : ""}>
                <td>{o.text}{chosen && <b> (advised)</b>}</td>
                <td className="n">{o.possible ? money(o.cost) : "not possible"}</td>
                <td>{o.mode === "work" && (o.possible ? "All the work fits before the test day." : g.tight)}
                  {o.mode === "split" && (o.possible ? `${money(g.gate.mobilise)} to bring the crew back, ${g.freeToMove ? "" : "idle crew hours, "}late days at ${money(g.gate.lateDay)}.` : o.cost === 0 && g.lateDays === 0 ? "No need to split." : "No test can be proven in time.")}
                  {o.mode === "move" && (g.freeToMove ? `Only late days: notice is ${plural(g.gate.noticeDays, "working day")}, so moving is free until ${show(g.decideBy)}.` : `Less than ${plural(g.gate.noticeDays, "working day")} left, so the booked crew must be paid.`)}</td>
              </tr>
            );
          })}
          <tr><td>Go ahead as reported</td><td className="n">{money(g.asReported)}</td><td>{g.asReportedCapped ? `The people based here cannot close the work, so ${HORIZON} late days are counted.` : g.asReported ? "The crew stands idle at the first blocked test, and the work starts that day." : g.noRunner ? "The evidence holds, but nobody placed here can run the tests." : "Safe here: the evidence holds."}</td></tr>
        </tbody>
      </table></div>

      {work.length > 0 && <>
        <h3>Work to close it</h3>
        <p>{here.filter((p) => Object.keys(p.work).length).map((p) => `${p.person.id}${p.travels ? " (travels here)" : ""}: ${Object.entries(p.work).map(([l, h]) => `${hours(h)} ${l}`).join(", ")}`).join(". ")}.</p>
        <div className="scroll"><table>
          <thead><tr><th>Where</th><th>Lane</th><th className="n">Rechecks</th><th className="n">Corrections</th><th className="n">Hours</th></tr></thead>
          <tbody>{work.map((w) => <tr key={w.part}><td><code>{w.part}</code></td><td>{w.lane}</td><td className="n">{w.rechecks}</td><td className="n">{w.corrections}</td><td className="n">{+w.hours.toFixed(2)}</td></tr>)}</tbody>
        </table></div>
      </>}

      <div className="row"><h3>Check sheet</h3><span className="grow" />
        <label>Show <select value={filter} onChange={(e) => setFilter(e.target.value as typeof filter)}>
          <option value="gaps">Not proven</option><option value="none">In no test</option><option value="all">All points</option>
        </select></label>
      </div>
      {stored && <p className={storedOpen.length ? "warn" : "ok"} role="status">{storedOpen.length ? `The check of ${stored} is stored, but it proves nothing yet. ${storedOpen.map((f) => f.text).join(" ")}` : `The check of ${stored} is stored. The point is proven.`}</p>}
      {listed.length ? <div className="scroll"><table className="stack">
        <thead><tr><th>Point</th><th>Field</th><th>Screen</th><th>Checked</th><th>Finding</th><th /></tr></thead>
        <tbody>{(every ? listed : listed.slice(0, SHOWN)).map((p) => (
          <tr key={p.id}>
            <td><code>{p.id}</code><small>{p.what}</small></td><td data-label="Field">{p.field} {p.field && p.unit}</td><td data-label="Screen">{p.screen} {p.screen && p.unit}</td>
            <td data-label="Checked">{p.result ? <>{p.checkedOn}<small>{[p.signedBy, p.cosignedBy].filter(Boolean).join(" + ")}</small></> : "never"}</td>
            <td className="wide" data-label="Finding">{checking === p.id ? <CheckForm data={data} point={p} edit={edit} close={() => setChecking("")} stored={() => setStored(p.id)} />
              : open(p) ? j.findings.get(p.id)!.map((f) => <div key={f.kind + f.group}>{f.text}</div>) : "Proven"}</td>
            <td>{checking !== p.id && <button onClick={() => { setChecking(p.id); setStored(""); }}>Record a check</button>}</td>
          </tr>))}</tbody>
      </table></div> : <p>None.</p>}
      {listed.length > SHOWN && <p className="hint"><button onClick={() => setEvery(!every)}>{every ? `Show the first ${SHOWN}` : `Show all ${listed.length} points`}</button></p>}
    </section>
  );
}

function CompareForm({ data, change, edit, close }: { data: Data; change: Change; edit: Edit; close: () => void }) {
  const [text, setText] = useState("");
  const [result, setResult] = useState<CompareResult | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const use = () => {
    const r = readCompare(data, change, text);
    setResult(r);
    if (!r.ok) return;
    const more = r.unnamed.length ? ` It touched ${plural(r.unnamed.length, "point")} the record did not name: ${r.unnamed.join(", ")}.` : "";
    const kept = r.missing.length ? ` The record also names ${r.missing.join(", ")}, which the report does not show, so ${r.missing.length === 1 ? "it stays" : "they stay"} unproven.` : "";
    const next = data.changes.map((c) => (c === change ? { ...c, compare: true, touched: r.touched } : c));
    if (!r.touched.length) { setErrors(["No changed point sits behind this part. Look again at which part was changed."]); return; }
    const found = edit(`The compare for ${change.id} is in: ${plural(r.touched.length - r.missing.length, "point")} changed.${more}${kept}`, { ...data, changes: next });
    setErrors(found);
    if (!found.length) scrollTo({ top: 0 });
  };
  return (
    <div className="form">
      <label htmlFor="compare">Paste the before/after report for {change.on}. Changed lines start with +, - or ~.</label>
      <textarea id="compare" rows={8} value={text} onChange={(e) => { setText(e.target.value); setResult(null); setErrors([]); }} spellCheck={false} />
      {result && !result.ok && <p className="warn" role="alert">Not accepted. {result.why}</p>}
      {errors.map((e) => <p className="warn" role="alert" key={e}>{e}</p>)}
      <div className="row">
        <button className="main" onClick={use} disabled={!text.trim()}>Use this compare</button>
        {sampleCompare.includes(`: ${change.on}\n`) && <button onClick={() => { setText(sampleCompare); setResult(null); }}>Load sample compare</button>}
        <button onClick={close}>Cancel</button>
      </div>
    </div>
  );
}

function CheckForm({ data, point: p, edit, close, stored }: { data: Data; point: Point; edit: Edit; close: () => void; stored: () => void }) {
  const [field, setField] = useState(""), [screen, setScreen] = useState("");
  const [by, setBy] = useState(data.people[0]?.id ?? ""), [co, setCo] = useState("");
  const [time, setTime] = useState("");
  const changedToday = data.changes.some((c) => c.gate === p.gate && c.madeOn.startsWith(data.today));
  const [errors, setErrors] = useState<string[]>([]);
  const store = () => {
    const next: Point = { ...p, result: "pass", field: field.trim(), screen: screen.trim(), checkedOn: time ? `${data.today} ${time}` : data.today, signedBy: by, cosignedBy: co };
    const found = edit(`Check recorded for ${p.id}.`, { ...data, points: data.points.map((x) => (x === p ? next : x)) });
    if (found.length) setErrors(found); else { close(); stored(); }
  };
  const names = data.people.map((x) => <option key={x.id}>{x.id}</option>);
  return (
    <div className="form">
      <div className="row">
        <label>Field reading <input value={field} onChange={(e) => setField(e.target.value)} size={8} /></label>
        <label>Screen reading <input value={screen} onChange={(e) => setScreen(e.target.value)} size={8} /></label>
        {changedToday && <label>Time of the check <input type="time" value={time} onChange={(e) => setTime(e.target.value)} /></label>}
        <label>Signed by <select value={by} onChange={(e) => setBy(e.target.value)}>{names}</select></label>
        <label>Second signature <select value={co} onChange={(e) => setCo(e.target.value)}><option value="">none</option>{names}</select></label>
      </div>
      {errors.map((e) => <p className="warn" role="alert" key={e}>{e}</p>)}
      <div className="row"><button className="main" onClick={store} disabled={!field.trim() || !screen.trim()}>Store the check</button><button onClick={close}>Cancel</button></div>
    </div>
  );
}
