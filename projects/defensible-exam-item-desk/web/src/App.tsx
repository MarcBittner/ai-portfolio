import { useCallback, useEffect, useRef, useState } from "react";
import { Refused, api } from "./api";
import { ItemView } from "./ItemView";
import type { Counts, Desk, Draft, ExamSet, Result, Sample } from "./types";
import { SAY, begin, firstItem, guess, headline, nextJob, swapItem, time } from "./view";

const KEY = "exam-item-desk-1";

function start(s: ExamSet, minutes: Counts): Desk {
  return { id: s.id, text: s.text, terms: s.terms, hours: s.hours, need: s.need, least: s.least, minutes, confirmed: {}, out: [], open: "" };
}
const toItem = () => requestAnimationFrame(() => document.getElementById("item")?.scrollIntoView({ block: "start" }));
const toTop = () => requestAnimationFrame(() => window.scrollTo(0, 0));

/** One desk for each exam, so changing the exam loses nothing. */
function stored(): { last: string; desks: Record<string, Desk> } {
  try {
    const all = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (all && typeof all.last === "string" && all.desks) return all;
  } catch { /* Unreadable: start again. */ }
  return { last: "", desks: {} };
}
function saved(id = stored().last): Desk | null {
  const d = stored().desks[id];
  return d && typeof d.text === "string" && d.need && d.minutes && Array.isArray(d.out) ? d : null;
}

function Numbers({ title, values, about, onChange }: { title: string; values: Counts; about?: Record<string, string>; onChange: (v: Counts) => void }) {
  return (
    <fieldset><legend>{title}</legend>
      {Object.entries(values).map(([k, v]) => (
        <label key={k}>{about?.[k] ?? k}
          <input type="number" min={0} max={title.startsWith("Minutes") ? 10000 : 200} value={v} onFocus={(e) => e.target.select()} onChange={(e) => onChange({ ...values, [k]: Math.max(0, Math.floor(Number(e.target.value) || 0)) })} />
        </label>
      ))}
    </fieldset>
  );
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");
  const turn = useRef(0);
  const later = useRef(0);
  /** The last state the server could read. Only this one is stored. */
  const good = useRef<Desk | null>(null);

  const keep = useCallback((d: Desk, checked = d) => {
    setDesk(d); good.current = checked;
    try { localStorage.setItem(KEY, JSON.stringify({ last: checked.id, desks: { ...stored().desks, [checked.id]: checked } })); } catch { /* A full store only costs the visitor a reload. */ }
  }, []);

  const run = useCallback(async (work: (live: () => boolean) => Promise<void>) => {
    const mine = ++turn.current;
    const live = () => mine === turn.current;
    setBusy(true); setError("");
    try { await work(live); } catch (e) { if (live()) { setError(e instanceof Error ? e.message : "Something went wrong. Try again."); toTop(); } }
    if (live()) setBusy(false);
  }, []);

  /** Checks a new state of the desk. It becomes the state only when the check could read it. */
  const check = useCallback((next: Desk, box: "keep" | "replace" = "keep", then?: () => void) => run(async (live) => {
    window.clearTimeout(later.current);
    const r = await api.check(next);
    if (!live()) return;
    const open = r.items.some((i) => i.id === next.open) ? next.open : firstItem(r);
    // Text that was typed into the batch box and not checked yet stays there.
    const before = good.current?.text;
    setResult(r); setDraft(null); setText((now) => (box === "replace" || now === before ? next.text : now)); keep({ ...next, open });
    then?.();
  }), [keep, run]);

  const boot = useCallback((fresh: boolean) => run(async (live) => {
    const s = await api.sample();
    if (!live()) return;
    setSample(s);
    const old = fresh ? null : saved();
    let d = old ?? start(s.sets[0], s.minutes);
    let r: Result;
    try { r = await api.check(d); } catch (e) {
      if (!old || !(e instanceof Refused)) throw e;
      d = start(s.sets[0], s.minutes); r = await api.check(d);
    }
    if (!live()) return;
    setResult(r); setDraft(null); setText(d.text);
    keep({ ...d, open: r.items.some((i) => i.id === d.open) ? d.open : firstItem(r) });
  }), [keep, run]);

  useEffect(() => { void boot(false); }, [boot]);

  if (!result || !desk || !sample) {
    return <main><h1>Defensible exam item desk</h1>{error ? <><p className="error" role="alert">{error}</p><button className="main" onClick={() => void boot(false)}>Try again</button></> : <p role="status">Working through the items…</p>}</main>;
  }
  const plan = result.plan;
  const item = result.items.find((i) => i.id === desk.open) ?? result.items[0];
  const show = (id: string, jump = true) => {
    keep({ ...desk, open: id }, { ...(good.current ?? desk), open: id }); setDraft(null);
    if (jump && window.innerWidth < 900) toItem();
  };
  /** Number fields answer while typing, but wait for the last key. */
  const soon = (next: Desk) => {
    turn.current++; setDesk(next); window.clearTimeout(later.current);
    later.current = window.setTimeout(() => void check(next), 350);
  };
  const set = sample.sets.find((s) => s.id === desk.id) ?? sample.sets[0];
  const first = begin(result);
  const over = plan.work.findIndex((w) => !w.fits);

  return (
    <main>
      <header>
        <div>
          <h1>Defensible exam item desk</h1>
          <p>For the subject matter expert who signs off a certification exam. It works out each calculation item, finds the ones with a wrong key or two answers a candidate can defend, and shows the shortest way to a full form.</p>
        </div>
        <div className="row">
          <label className="inline">Exam <select value={desk.id} onChange={(e) => { const s = sample.sets.find((x) => x.id === e.target.value); if (s) void check(saved(s.id) ?? start(s, sample.minutes), "replace"); }}>
            {sample.sets.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select></label>
          <button disabled={busy} onClick={() => void check(start(set, sample.minutes), "replace")}>Reset sample data</button>
        </div>
      </header>
      {error && <p className="error" role="alert">{error} The results below are from the last check that worked.</p>}
      <section className={`verdict ${plan.work.length === 0 ? "full" : plan.reachable ? "near" : "far"}`} aria-live="polite">
        <h2>{headline(plan)}</h2>
        <div className="row">
          <span>{plan.work.length === 0 ? "No work is left." : `The shortest way takes ${time(plan.minutes)}.`} You have</span>
          <label className="inline"><input aria-label="Hours until the form is frozen" type="number" min={0} max={1000} step={0.5} value={desk.hours} onChange={(e) => soon({ ...desk, hours: Math.min(1000, Math.max(0, Number(e.target.value) || 0)) })} /> hours until the form is frozen.</label>
        </div>
        {plan.short.length > 0 && <p>Out of reach today: {plan.short.join("; ")}. Find more time, or ask for fewer items below.</p>}
        <ul className="domains" aria-label="Ready items per domain">
          {plan.domains.map((d) => <li key={d.name}>{d.name} <b className={d.ready >= d.need ? "enough" : "gap"}>{d.ready} of {d.need} ready</b></li>)}
        </ul>
        {first.id && <button className="main" onClick={() => { show(first.id, false); toItem(); }}>{first.say}</button>}
      </section>
      <div className="columns">
        <section aria-label="Work to do">
          <h2>What to do, quickest first</h2>
          {plan.work.length === 0 && <p>Nothing. The form can be frozen.</p>}
          <ol className="jobs">
            {plan.work.map((w, k) => (
              <li key={w.id || `new-${k}`}>
                {k === over && <p className="cut">Your time ends here</p>}
                <button className="job" disabled={!w.id} aria-pressed={w.id === item.id} onClick={() => show(w.id)}>
                  <b>{w.id || "New"}</b><span><span className={`state ${w.state}`}>{SAY[w.state]}</span><small>{w.domain}, {w.level} level</small></span><span className="clock">{w.minutes} min<small>{time(w.by)} so far</small></span>
                </button>
              </li>
            ))}
          </ol>
          {result.pairs.map((p) => <p key={p.a + p.b} className="tip">{p.why} The plan uses at most one of them.</p>)}
          <p className="note">Keys in this form: {guess(plan.keys)}</p>
        </section>
        <ItemView item={item} out={desk.out.includes(item.id)} needed={plan.picked.includes(item.id)} busy={busy} draft={draft} next={nextJob(plan, item.id)}
          onRepair={() => void run(async (live) => { const d = await api.repair(item.text, desk.terms); if (live()) setDraft(d); })}
          onUse={(t) => void check({ ...desk, text: swapItem(result.items, item.id, t) }, "keep", toItem)}
          onDrop={() => setDraft(null)}
          onConfirm={() => void check({ ...desk, confirmed: { ...desk.confirmed, [item.id]: item.text } })}
          onOut={() => void check({ ...desk, out: desk.out.includes(item.id) ? desk.out.filter((x) => x !== item.id) : [...desk.out, item.id] })}
          onNext={() => show(nextJob(plan, item.id))} />
      </div>
      <section aria-label="All items">
        <h2>All {result.items.length} items</h2>
        <div className="scroll"><table className="all">
          <thead><tr><th>Item</th><th>State</th><th>Domain</th><th>Level</th><th>In the plan</th><th>First finding</th></tr></thead>
          <tbody>{result.items.map((i) => (
            <tr key={i.id}><td><button className="small" onClick={() => { show(i.id, false); toItem(); }}>{i.id}</button></td>
              <td><span className={`state ${i.state}`}>{SAY[i.state]}</span></td><td data-name="Domain">{i.domain}</td><td data-name="Level">{i.counts_as}</td><td data-name="In the plan">{desk.out.includes(i.id) ? "left out" : plan.picked.includes(i.id) ? "yes" : "no"}</td><td>{i.findings[0]?.text ?? ""}</td></tr>
          ))}</tbody>
        </table></div>
        {plan.strays.length > 0 && <p className="tip">Not in the blueprint, so not used: {plan.strays.join(", ")}.</p>}
      </section>
      <section aria-label="Blueprint and time">
        <h2>Blueprint and time</h2>
        <p className="note">Change a number and the plan is worked out again. The minutes are assumptions: put in your own.</p>
        <div className="sets">
          <Numbers title="Items per domain" values={desk.need} onChange={(need) => soon({ ...desk, need })} />
          <Numbers title="At least per level" values={desk.least} onChange={(least) => soon({ ...desk, least })} />
          <Numbers title="Minutes per job" values={Object.fromEntries(Object.entries(desk.minutes).filter(([k]) => k !== "clean"))} about={SAY} onChange={(m) => soon({ ...desk, minutes: { ...m, clean: 0 } })} />
        </div>
      </section>
      <section aria-label="Your own batch">
        <h2>Your own batch</h2>
        <p>Paste items in this format, with a blank line between them. For items with other domains, press the second button. The box also holds your repairs: copy the text to take it with you.</p>
        <textarea className="tall" aria-label="Batch text" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
        <label>House terms, one per line<textarea aria-label="House terms" value={desk.terms} onChange={(e) => setDesk({ ...desk, terms: e.target.value })} /></label>
        <div className="row">
          <button className="main" disabled={busy} onClick={() => void check({ ...desk, text }, "replace", toTop)}>Check this batch</button>
          <button disabled={busy} onClick={() => void run(async (live) => {
            const pool: Counts = {};
            for (const m of text.matchAll(/^\s*domain\s*:\s*(.+?)\s*$/gim)) pool[m[1]] = (pool[m[1]] ?? 0) + 1;
            if (!Object.keys(pool).length) throw new Error("There is no Domain line in the text.");
            window.clearTimeout(later.current);
            const next = { ...desk, text, need: pool, least: {}, out: [], confirmed: {} };
            const r = await api.check(next);
            if (live()) { setResult(r); setDraft(null); keep({ ...next, open: firstItem(r) }); toTop(); }
          })}>Check it and use every item in it</button>
          <span role="status">{busy ? "Working…" : ""}</span>
        </div>
      </section>
      <footer>The items and the blueprint are invented. The server keeps no item. {sample.model ? "A repair sends that one item to a language model." : "No model is connected, so the built-in rules draft the repairs."}</footer>
    </main>
  );
}
