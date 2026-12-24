"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { post, save, text } from "./api";
import { Cell, FRESH, nextStep, restore, sentence, signed, startFor, State, Trial, View, money } from "./lib";
import Own from "./Own";
import Skill, { Says } from "./Skill";

const KEY = "judge-changeover-desk";
const remember = (s: State) => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* a full or closed store only costs the reload */ } };

const mark = (c: Cell) => (c.released ? "✓" : c.ready ? "→" : c.verdict === "keep" || c.verdict === "rate" ? "✕" : "!");
const look = (c: Cell) => (c.released ? "done" : c.ready ? "ready" : c.verdict === "keep" || c.verdict === "rate" ? "stop" : "wait");

export default function Page() {
  const [state, setState] = useState<State>(FRESH);
  const [view, setView] = useState<View | null>(null);
  const [trial, setTrial] = useState<Trial | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [customer, setCustomer] = useState("");
  const [own, setOwn] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [runError, setRunError] = useState("");
  const [ownError, setOwnError] = useState("");
  const [tolerance, setTolerance] = useState("3");
  const [price, setPrice] = useState("0.05");
  const working = useRef(false);
  const result = useRef<HTMLDivElement>(null);

  /** One change at a time: a second click while one is under way does nothing. */
  const act = useCallback(async (job: () => Promise<void>, fail: (m: string) => void = setError) => {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    setError("");
    setOwnError("");
    try { await job(); } catch (e) { fail((e as Error).message); }
    working.current = false;
    setBusy(false);
  }, []);

  const show = useCallback(async (next: State) => {
    const got = await post<View>("/api/desk", next);
    const fixed = { ...next, start: got.start, released: got.cells.filter((c) => c.released).map((c) => c.id) };
    setState(fixed);
    setView(got);
    remember(fixed);
    return got;
  }, []);

  const home = (got: View) => { setOpen(got.lead?.cell ?? got.cells[0].id); setCustomer(got.lead?.customer ?? got.customers[0]); };

  const load = useCallback((kept: State) => act(async () => {
    setState(kept); // so that “Try again” asks for the same work, not for a fresh desk
    setTolerance(String(kept.tolerance));
    setPrice(String(kept.price));
    home(await show(kept));
  }), [act, show]);

  useEffect(() => {
    let kept: State = FRESH;
    try { kept = restore(localStorage.getItem(KEY)); } catch { /* storage closed */ }
    load(kept);
  }, [load]);

  const reset = () => act(async () => {
    setTrial(null); setOwn(false); setRunError(""); setTolerance("3"); setPrice("0.05");
    home(await show(FRESH));
  });
  const settle = (key: "tolerance" | "price", typed: string, low: number, high: number) => {
    const value = Number(typed);
    if (value === state[key]) return;
    if (!typed.trim() || !(value >= low && value <= high)) {
      setError(`${key === "price" ? "The price" : "The limit"} must be a number from ${low} to ${high}. It is still ${state[key]}.`);
      (key === "price" ? setPrice : setTolerance)(String(state[key]));
      return;
    }
    act(async () => { setTrial(null); await show({ ...state, [key]: value, released: key === "price" ? state.released : [] }); });
  };
  const release = (ids: string[]) => act(async () => { setTrial(null); await show({ ...state, released: [...state.released, ...ids] }); });
  const run = (cell: string, timeout: boolean) => act(async () => {
    setRunError("");
    let now = state;
    try {
      for (;;) {
        const got = await post<{ state: State; done: number; todo: number }>("/api/run", { state: now, cell, timeout });
        now = got.state;
        await show(now);
        if (got.done >= got.todo) return;
      }
    } finally { remember(now); }
  }, setRunError);
  const missing = (cell: string) => act(async () => save(await text("/api/missing", { state, cell }), "scores-to-fill-in.csv"));
  const pick = (id: string, name?: string) => {
    setOpen(id);
    setRunError("");
    if (name) setCustomer(name);
    if (window.innerWidth < 1000) setTimeout(() => document.getElementById("skill")?.scrollIntoView({ behavior: "smooth" }), 30);
  };

  if (!view) return <main><h1>Did people get better, or did the judge change?</h1>{error ? <p className="error" role="alert">{error} <button className="link" onClick={() => load(state)}>Try again</button> <button className="link" onClick={reset}>Reset sample data</button></p> : <p className="dim">Loading the scores.</p>}</main>;

  const lead = view.lead && view.cells.find((c) => c.id === view.lead!.cell);
  const said = lead && lead.lines.find((l) => l.customer === view.lead!.customer);
  const chosen = view.cells.find((c) => c.id === open) ?? view.cells[0];
  const ready = view.cells.filter((c) => c.ready && !c.released);
  const step = nextStep(view, trial !== null);
  const name = (id: string) => { const [work, skill] = id.split("|"); return `${skill}, ${work}`; };

  return (
    <main>
      <p className="kicker">For the engineer who owns the scoring model behind private coaching and leader pages</p>
      <h1>Did people get better, or did the judge change?</h1>
      <p className="lead">Judge v4, a new scoring model, replaces v3. Leader pages and coaching advice are held at week {view.start - 1}. Decide, skill by skill, what v4 may publish.</p>

      {lead && said?.plan && <div className="sum" aria-label="The clearest example">
        <p><b>{lead.skill}</b>, {lead.work}, {said.customer}</p>
        <div><span>The leader page would say</span><b>{sentence(said.raw)}</b></div>
        <i aria-hidden>=</i>
        <div><span>The new judge</span><b>{signed(said.raw.change! - said.plan.change!)}</b></div>
        <i aria-hidden>{said.plan.change! < 0 ? "−" : "+"}</i>
        <div><span>The people{said.plan.word === "no clear change" ? ", no clear change" : ""}</span><b>{Math.abs(said.plan.change!).toFixed(1)}</b></div>
      </div>}

      <p className="step" role="status">{busy ? "Working." : step.cell ? <button className="link strong" onClick={() => pick(step.cell!)}>{step.text}</button> : step.text}</p>
      <div className="bar">
        <button disabled={busy} onClick={() => act(async () => { setTrial(await post<Trial>("/api/trial", state)); setTimeout(() => result.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 30); })}>Try v4 everywhere, on a copy</button>
        <button disabled={busy || !ready.length} onClick={() => release(ready.map((c) => c.id))}>Release what is ready ({ready.length})</button>
        <button className="quiet" disabled={busy} onClick={() => setOwn(!own)}>Use your own scores</button>
        <button className="quiet" disabled={busy} onClick={reset}>Reset sample data</button>
        <div className="settings"><label>Largest miss accepted, in points <input inputMode="decimal" value={tolerance} onChange={(e) => setTolerance(e.target.value)} onBlur={(e) => settle("tolerance", e.target.value, 1, 10)} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} /></label>
        <label>Price of one score, $ <input inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} onBlur={(e) => settle("price", e.target.value, 0, 100)} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} /></label></div>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {own && <Own now={state.csv} error={ownError} busy={busy} onClose={() => setOwn(false)} onUse={(csv) => act(async () => {
        home(await show({ ...FRESH, csv, start: startFor(state, csv), tolerance: state.tolerance, price: state.price }));
        setTrial(null); setOwn(false);
      }, setOwnError)} />}

      <div ref={result}>
        {trial && <section className="result bad-side">
          <h2>{trial.of ? `${trial.wrong.length} of ${trial.of} lines on leader pages would tell the wrong story` : "Nothing can be compared yet"}</h2>
          <p>{view.sample ? `Checked against v3 scores for weeks ${view.start} and ${view.last}. The sample holds them back and the plan never reads them.` : "Compared with what the decisions below say. Held skills are not counted."}
            {trial.advice && ` In private coaching, ${trial.advice.wrong} of ${trial.advice.of} messages would switch between “practise this next” (below 50) and “on track”.`} Nothing was published.</p>
          {trial.wrong.length > 0 && <div className="scroll short"><table>
            <thead><tr><th>Skill and work</th><th>Customer</th><th>v4 unchanged</th><th>{view.sample ? "v3, same weeks" : "This plan"}</th></tr></thead>
            <tbody>{trial.wrong.map((w) => <tr key={w.cell + w.customer}><td><button className="link" onClick={() => pick(w.cell, w.customer)}>{name(w.cell)}</button></td><td>{w.customer}</td><td><Says line={w.raw} /></td><td><Says line={w.right} /></td></tr>)}</tbody>
          </table></div>}
        </section>}
        {!trial && view.check && <section className="result good-side">
          <h2>{view.check.of ? `Released: ${view.check.same} of ${view.check.of} lines say what v3 would have said` : "Released"}</h2>
          <p>{view.check.of > 0 && "Checked after the release, against v3 scores the plan never read. "}{view.check.kept > 0 && `${view.check.kept} lines still use v3 itself and are not counted here. `}{view.check.advice.of > 0 && `In private coaching, ${view.check.advice.wrong} of ${view.check.advice.of} messages differ from v3’s.`}
            {view.spent.scores > 0 && ` Runs so far: ${view.spent.scores} scores, ${money(view.spent.cost)}.`}</p>
          {view.check.other.map((o) => <p key={o.cell + o.customer}><button className="link" onClick={() => pick(o.cell, o.customer)}>{name(o.cell)}, {o.customer}</button> differs. The page says <Says line={o.plan} />. v3 says <Says line={o.right} />.</p>)}
        </section>}
      </div>

      <div className="cols">
        <section aria-label="Decisions">
          <h2>What v4 may publish</h2>
          <div className="scroll"><table className="gridt" style={{ ["--n" as string]: view.works.length }}>
            <thead><tr><th>Skill</th>{view.works.map((w) => <th key={w}>{w}</th>)}</tr></thead>
            <tbody>{view.skills.map((s) => <tr key={s}><th scope="row">{s}</th>{view.works.map((w) => {
              const c = view.cells.find((x) => x.work === w && x.skill === s);
              return <td key={w} data-work={w}>{c ? <button className={`cell ${look(c)}`} aria-pressed={c.id === chosen.id} onClick={() => pick(c.id)}>
                <span><b aria-hidden>{mark(c)}</b> {c.released ? "Released" : c.label}</span>
                {c.shift && <small>v4 reads {signed(c.shift.mean)}</small>}
                {c.job && c.job.done > 0 && <small>{c.job.done} of {c.job.todo} scores in</small>}
              </button> : <span className="dim">No scores</span>}</td>;
            })}</tr>)}</tbody>
          </table></div>
          <p className="dim key">→ ready to release. ! needs scores first. ✕ v4 may not publish.</p>
          <p className="dim">{view.people} people, {view.customers.length} {view.customers.length === 1 ? "customer" : "customers"}, {view.scores.toLocaleString("en-US")} scores from 0 to 100. {view.sample ? "All of it is invented." : "Your own table."}</p>
        </section>
        <Skill key={chosen.id} view={view} cell={chosen} state={state} customer={customer} busy={busy} error={runError} onCustomer={setCustomer}
          onRelease={(id) => release([id])} onTakeBack={(id) => act(async () => { await show({ ...state, released: state.released.filter((x) => x !== id) }); })} onRun={run} onMissing={missing} />
      </div>
    </main>
  );
}
