import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { change, mergeWaiting, remember, type Step } from "./edit";
import { CALL, count, day, money } from "./format";
import Capability from "./Capability";
import DataPanel from "./DataPanel";
import type { Basis, CapabilityView, Review, Workspace } from "./types";

const KEY = "lab-to-core-handoff-call";
const BASIS: [Basis, string][] = [["signed", "customer signed: 60%"], ["asked", "customer asked: 25%"], ["guess", "our own guess: 5%"]];

const stored = (): Workspace | null => { try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; } };
const store = (w: Workspace) => { try { localStorage.setItem(KEY, JSON.stringify(w)); } catch { /* private window: the page works without it */ } };

export default function App() {
  const [shown, setShown] = useState<{ w: Workspace; review: Review } | null>(null);
  const [past, setPast] = useState<Step[]>([]);
  const [problems, setProblems] = useState<string[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [data, setData] = useState(false);
  const [busy, setBusy] = useState(false);
  const latest = useRef<Workspace | null>(null);
  const waiting = useRef<AbortController | null>(null);

  const show = useCallback(async (w: Workspace): Promise<"shown" | "refused" | "failed"> => {
    waiting.current?.abort();
    const mine = (waiting.current = new AbortController());
    setBusy(true);
    try {
      const review = await api.review(w, mine.signal);
      if (mine.signal.aborted) return "failed";
      setShown({ w, review });
      setProblems([]);
      store(w);
      return "shown";
    } catch (e) {
      if (!mine.signal.aborted) setProblems(e instanceof api.Refused ? e.problems : ["Something went wrong on this page. Reload it."]);
      return e instanceof api.Refused && e.status === 422 ? "refused" : "failed";
    } finally {
      if (waiting.current === mine) setBusy(false);
    }
  }, []);

  /** Applies an edit to the newest data, not to what the last answer happened to show. */
  const edit = useCallback(async (what: string, f: (w: Workspace) => Workspace, typed = false) => {
    const before = latest.current;
    if (!before) return;
    const after = f(before);
    if (after === before) return;
    latest.current = after;
    setPast((p) => remember(p, { w: before, what }, typed));
    if ((await show(after)) !== "shown" && latest.current === after) {
      latest.current = before;
      setPast((p) => (p[p.length - 1]?.w === before ? p.slice(0, -1) : p));
    }
  }, [show]);

  const undo = () => {
    const last = past[past.length - 1];
    if (!last) return;
    setPast(past.slice(0, -1));
    latest.current = last.w;
    void show(last.w);
  };

  const reset = useCallback(async () => {
    try {
      const w = await api.sample();
      const before = latest.current;
      latest.current = w;
      if (before) setPast((p) => remember(p, { w: before, what: "Reset sample data" }, true));
      setOpen(null);
      setData(false);
      await show(w);
    } catch (e) { setProblems(e instanceof api.Refused ? e.problems : ["The sample could not be loaded."]); }
  }, [show]);

  /** Kept data gives way to the sample only when the server refuses it, not when the server is away. */
  const start = useCallback(async () => {
    const old = stored();
    if (old) {
      latest.current = old;
      if ((await show(old)) !== "refused") return;
      latest.current = null;
    }
    await reset();
  }, [show, reset]);
  useEffect(() => { void start(); }, [start]);

  if (!shown) return <main className="page"><p className="lead">{problems.length ? problems.join(" ") : "Working out the handoff call"}</p>
    {problems.length > 0 && <button className="main" onClick={() => void start()}>Try again</button>}</main>;

  const { w, review } = shown;
  const id = w.capabilities.some((c) => c.id === open) ? open! : review.chosen ?? review.capabilities[0].id;
  const c = w.capabilities.find((x) => x.id === id)!;
  const view = review.capabilities.find((x) => x.id === id)!;
  const trap = review.capabilities.flatMap((v) => v.waiting.filter((x) => x.verdict === "Hold" && v.call === "take").map((x) => ({ v, x })))[0];
  const trapped = trap && w.capabilities.find((x) => x.id === trap.v.id)!;
  const trapCommit = trapped?.waiting.find((m) => m.id === trap!.x.commit);
  const last = past[past.length - 1];

  return <main className="page" aria-busy={busy}>
    {busy && <p className="busy" role="status">Working out the plan</p>}
    <header>
      <div>
        <p className="kicker">Handoff call, R&D to Core Engineering</p>
        <h1>Which prototype can Core take on {day(w.opening)}?</h1>
        <p className="lead">For whoever leads R&D engineering. A green tick says a test passed once. This page checks whether the code behind each tick has changed since, and what it takes to prove it again.</p>
      </div>
      <div className="tools">
        <button onClick={() => setData(!data)} aria-expanded={data}>{data ? "Close your data" : "Use your own data"}</button>
        <button onClick={() => void reset()}>Reset sample data</button>
      </div>
    </header>

    {data && <DataPanel key={JSON.stringify(w).length} w={w} apply={async (next) => { const before = latest.current; const review = await api.review(next); latest.current = next; if (before) setPast((p) => [...p, { w: before, what: "Your data" }]); waiting.current?.abort(); setShown({ w: next, review }); setProblems([]); store(next); setOpen(null); setData(false); }} />}

    {problems.length > 0 && <div className="problem" role="alert"><ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul><button onClick={() => latest.current && void show(latest.current)}>Try again</button></div>}

    {last && <div className="undo"><span>Last change: {last.what}</span><button onClick={undo}>Undo</button></div>}

    <section className={"answer " + (review.chosen ? "yes" : "no")} aria-live="polite">
      <div>
        <h2>{review.headline}</h2>
        <ul>{review.because.map((b) => <li key={b}>{b}</li>)}</ul>
        {trapCommit && <p className="try">Try this: <button className="main" onClick={() => { setOpen(trap!.v.id); void edit(`Merged ${trapCommit.id}. ${trap!.x.reason}`, (x) => change(x, trap!.v.id, (y) => mergeWaiting(y, trapCommit.id))); }}>Merge it and see</button> <span>{trapCommit.id}: {trapCommit.by} wants to "{trapCommit.summary.toLowerCase()}" in {trapped!.name}.</span></p>}
      </div>
      <Settings w={w} days={review.workingDays} edit={edit} />
    </section>

    <Table w={w} review={review} id={id} open={(x) => { setOpen(x); requestAnimationFrame(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth", block: "start" })); }} edit={edit} />
    <Capability key={c.id} w={w} c={c} view={view} edit={edit} />
    <footer>The prototypes, people and figures are invented. The server stores nothing: your changes stay in this browser.</footer>
  </main>;
}

function Settings({ w, days, edit }: { w: Workspace; days: number; edit: Edit }) {
  return <div className="settings">
    <label>Core's opening<input type="date" value={w.opening} min={w.today} onChange={(e) => { const v = e.target.value; if (v) void edit("Core's opening", (x) => ({ ...x, opening: v }), true); }} /></label>
    <NumberField label="Engineer hours a day" value={w.hoursPerDay} min={1} max={400} set={(n) => void edit("Hours a day", (x) => ({ ...x, hoursPerDay: n }), true)} />
    <NumberField label="Cost of an hour, $" value={w.hourlyCost} min={0} max={10000} set={(n) => void edit("Cost of an hour", (x) => ({ ...x, hourlyCost: n }), true)} />
    <p>Today is {day(w.today)}. {count(days, "working day")} left, one team, one prototype.</p>
  </div>;
}

export type Edit = (what: string, f: (w: Workspace) => Workspace, typed?: boolean) => Promise<void>;

export function NumberField({ label, value, min, max, set, hide }: { label: string; value: number; min: number; max: number; set: (n: number) => void; hide?: boolean }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const ok = text.trim() !== "" && Number.isFinite(n) && n >= min && n <= max;
  return <label>{hide ? <span className="sr">{label}</span> : label}<input type="number" value={text} min={min} max={max} aria-invalid={!ok}
    onChange={(e) => { const t = e.target.value; setText(t); const v = Number(t); if (t.trim() !== "" && Number.isFinite(v) && v >= min && v <= max) set(v); }}
    onBlur={() => setText(String(value))} />{!ok && <small className="bad">{min} to {max.toLocaleString("en-US")}</small>}</label>;
}

function Table({ w, review, id, open, edit }: { w: Workspace; review: Review; id: string; open: (id: string) => void; edit: Edit }) {
  const work = (v: CapabilityView) => v.plan ? (v.plan.days === 0 ? "none" : `${count(v.plan.hours, "hour")}, ${count(v.plan.days, "day")}`) : "no way yet";
  return <section>
    <h2 className="sr">All prototypes</h2>
    <div className="scroll"><table className="all">
      <thead><tr><th>Prototype</th><th>Ticked in the lab</th><th>Still proved</th><th>Work to be ready</th><th>Ready, if started today</th><th>Worth a year</th><th>Call</th></tr></thead>
      <tbody>{review.capabilities.map((v) => {
        const c = w.capabilities.find((x) => x.id === v.id)!;
        return <tr key={v.id} className={v.id === id ? "on" : ""}>
          <td><button className="link" onClick={() => open(v.id)} aria-pressed={v.id === id}>{c.name}</button></td>
          <td className="num">{v.ticked} of {v.total}</td>
          <td className="num"><b className={v.proved < v.ticked ? "bad" : ""}>{v.proved} of {v.total}</b></td>
          <td>{work(v)}</td>
          <td>{v.ready ? day(v.ready) : "no date"}{v.daysShort > 0 && <small className="bad"> {count(v.daysShort, "day")} late</small>}</td>
          <td><b>{money(v.expected)}</b> <small>of {money(c.demand.yearly)}</small>
            <select aria-label={`Demand for ${c.name}`} title={c.demand.source} value={c.demand.basis} onChange={(e) => { const b = e.target.value as Basis; void edit(`Demand for ${c.name}`, (x) => change(x, v.id, (y) => ({ ...y, demand: { ...y.demand, basis: b } }))); }}>
              {BASIS.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></td>
          <td><span className={"chip " + CALL[v.call][1]}>{CALL[v.call][0]}</span></td>
        </tr>;
      })}</tbody>
    </table></div>
  </section>;
}
