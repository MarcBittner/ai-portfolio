import { useEffect, useMemo, useRef, useState } from "react";
import { LogView } from "./LogView";
import { FAULTS, OUTCOME, post, SAFEGUARDS, say, START, handoff, type Case, type Cause, type Outcome, type Rehearsal, type Setup, type Targets, type Wait } from "./model";

type Tab = "rehearsal" | "log" | "handoff";
const TABS: { id: Tab; label: string }[] = [{ id: "rehearsal", label: "Rehearsal" }, { id: "log", label: "Your own log" }, { id: "handoff", label: "Handoff sheet" }];
const here = (): Tab => TABS.find((t) => `#${t.id}` === location.hash)?.id ?? "rehearsal";
const KEY = "message-fallback-rehearsal/1";
function load(): Setup {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null") as Setup | null;
    return s ? { options: { ...START.options, ...s.options }, faults: { ...START.faults, ...s.faults }, targets: { ...START.targets, ...s.targets } } : START;
  } catch { return START; }
}

export function App() {
  const [setup, setSetup] = useState<Setup>(load);
  const [run, setRun] = useState<Rehearsal | null>(null);
  const [before, setBefore] = useState<Rehearsal | null>(null);
  const [waits, setWaits] = useState<Wait[] | null>(null);
  const [error, setError] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>(here);
  const [again, setAgain] = useState(0);
  const [busy, setBusy] = useState(false);
  const last = useRef<Rehearsal | null>(null);

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(setup)); } catch { /* a private window: the page still works */ }
    const stop = new AbortController();
    const go = setTimeout(() => {
      const failed = (e: Error) => { if (!stop.signal.aborted) { setError(e.message); setBusy(false); } };
      setBusy(true);
      // The result first, then the table: together they would share one processor and both come late.
      post<Rehearsal>("/api/rehearse", setup, stop.signal)
        .then((r) => { setBefore(last.current); last.current = r; setRun(r); setBusy(false); setError(""); return post<Wait[]>("/api/waits", setup, stop.signal); })
        .then(setWaits).catch(failed);
    }, last.current ? 120 : 0);
    return () => { clearTimeout(go); stop.abort(); };
  }, [setup, again]);

  useEffect(() => setWaits(null), [setup]);
  // Each view has an address, so that back and reload keep the reader's place.
  useEffect(() => { const moved = () => setTab(here()); window.addEventListener("popstate", moved); return () => window.removeEventListener("popstate", moved); }, []);
  const open = (id: Tab) => { if (id !== tab) history.pushState(null, "", `#${id}`); setTab(id); window.scrollTo(0, 0); };

  const option = (part: Partial<Setup["options"]>) => { setPicked(null); setSetup((s) => ({ ...s, options: { ...s.options, ...part } })); };
  const reset = () => { last.current = null; setBefore(null); setPicked(null); setSetup({ ...START }); open("rehearsal"); };
  const firstOpen = run?.causes.find((c) => c.fix);
  const ref = picked && run?.cases[picked] ? picked : firstOpen?.refs[0] ?? run?.causes[0]?.refs[0] ?? (run ? Object.keys(run.cases)[0] : null);
  const allOn = SAFEGUARDS.every((s) => setup.options[s.id]);
  const toWaits = () => document.getElementById("waits")?.scrollIntoView({ behavior: "smooth" });
  const show = (r: string) => {
    setPicked(r);
    if (window.innerWidth < 1000) requestAnimationFrame(() => document.getElementById("trace")?.scrollIntoView({ behavior: "smooth" }));
  };

  return (
    <>
      <header>
        <div><h1>Message fallback rehearsal</h1><p>For the engineer who takes a messaging integration live</p></div>
        <nav aria-label="Views">
          {TABS.map(({ id, label }) => <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => open(id)}>{label}</button>)}
          <button className="reset" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      <main>
        {error && <p className="error" role="alert">{error} <button onClick={() => setAgain(again + 1)}>Try again</button></p>}
        {!run && !error && <p className="wait">Running 400 customers through the integration...</p>}
        {run && tab === "rehearsal" && (
          <div aria-busy={busy} className={busy ? "busy" : ""}>
            <Verdict r={run} before={before} picked={ref} onPick={show} allOn={allOn} onAll={() => option(Object.fromEntries(SAFEGUARDS.map((s) => [s.id, true])))} onWaits={toWaits} onSheet={() => open("handoff")} targets={setup.targets} onTarget={(t) => setSetup((s) => ({ ...s, targets: { ...s.targets, ...t } }))} />
            <div className="two">
              <Causes r={run} picked={ref} onPick={show} onFix={(fix) => (fix === "fallback_after" ? toWaits() : option({ [fix]: true }))} />
              {ref && <Trace id={ref} c={run.cases[ref]} text={run.causes.find((c) => c.cause === run.cases[ref].cause && c.outcome === run.cases[ref].outcome)} />}
            </div>
            <div className="two even">
              <section><h2>What the integration does</h2>
                <ul className="switches">{SAFEGUARDS.map((s) => (
                  <li key={s.id}><label><input type="checkbox" checked={setup.options[s.id]} onChange={(e) => option({ [s.id]: e.target.checked })} /><span><b>{s.name}</b><small>{s.does}</small></span></label></li>
                ))}</ul>
              </section>
              <section id="waits"><h2>How long to wait before the SMS</h2>
                <p>A short wait sends more people both messages. A long wait makes the SMS late. Each row is a full rehearsal with the switches as they are now.</p>
                {!waits && <p className="note" role="status">Rehearsing nine waiting times...</p>}
                {waits && <Waits rows={waits} now={setup.options.fallback_after} allOn={allOn} onUse={(fallback_after) => { option({ fallback_after }); window.scrollTo({ top: 0, behavior: "smooth" }); }} />}
              </section>
            </div>
            <details className="faults"><summary>Change the faults</summary>
              <p>These are assumptions. Put in what your provider and your customers' phones really do.</p>
              <div className="fields">{FAULTS.map((f) => <label key={f.id}>{f.name}<span><Num label={f.name} value={setup.faults[f.id]} min={f.min} max={f.max} whole={f.id === "per_second"} onChange={(n) => setSetup((s) => ({ ...s, faults: { ...s.faults, [f.id]: n } }))} />{f.unit}</span></label>)}</div>
            </details>
          </div>
        )}
        <div hidden={tab !== "log"}><LogView /></div>
        {run && tab === "handoff" && <Handoff r={run} />}
      </main>
      <footer>The shop, its customers and the provider are invented. The same settings give the same result, so what changes comes from the setting you changed.</footer>
    </>
  );
}

export function Num({ value, min, max, label, whole, onChange }: { value: number; min: number; max: number; label: string; whole?: boolean; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const ok = (t: string) => t.trim() !== "" && Number.isFinite(Number(t)) && Number(t) >= min && Number(t) <= max && (!whole || Number.isInteger(Number(t)));
  return <><input aria-label={label} inputMode="decimal" size={4} value={text} aria-invalid={!ok(text)} onChange={(e) => { setText(e.target.value); if (ok(e.target.value)) onChange(Number(e.target.value)); }} onBlur={() => { if (!ok(text)) setText(String(value)); }} />
    {!ok(text) && <em className="bad">{min} to {max}{whole ? ", whole" : ""}</em>}</>;
}

const NAME: Record<keyof Targets, string> = { twice: "got it twice", nothing: "got nothing, but could have", late: "got it late, after 2 minutes" };
function Verdict({ r, allOn, onAll, onWaits, onSheet, before, picked, onPick, targets, onTarget }: { r: Rehearsal; allOn: boolean; onAll: () => void; onWaits: () => void; onSheet: () => void; before: Rehearsal | null; picked: string | null; onPick: (ref: string) => void; targets: Targets; onTarget: (t: Partial<Targets>) => void }) {
  const o = r.options, failed = r.checks.filter((c) => !c.ok).length;
  return (
    <section className="verdict">
      <p className="scene">A shop tells 400 customers that their parcel comes today. The integration sends a rich message (RCS), and an SMS if no delivery receipt comes within {o.fallback_after} seconds. This simulated run adds faults that live providers have.</p>
      <h2 className={r.go ? "go" : "no"}>{r.go ? "Ready to go live." : "Do not go live yet."} <span>{r.go ? "All three sign-off limits are met." : `${failed} of 3 sign-off limits ${failed === 1 ? "is" : "are"} broken.`}</span></h2>
      <div className="guide">
        <p>{r.go ? "Give the settings, the results and what to watch to the customer's team." : allOn ? "All five fixes are on. What is left depends on how long the app waits before the SMS." : "See below why it goes wrong. Then switch on the fixes, and the same customers run again."}</p>
        {r.go ? <button className="fix" onClick={onSheet}>Open the handoff sheet</button> : allOn ? <button className="fix" onClick={onWaits}>Compare waiting times</button> : <button className="fix" onClick={onAll}>Switch on all five fixes</button>}
      </div>
      <div className="split">
        <ul className="checks">{r.checks.map((c) => {
          const was = before?.checks.find((b) => b.id === c.id)?.count;
          return <li key={c.id} className={`${c.id} ${c.ok ? "pass" : "fail"}`}><b>{c.count}</b><span>{NAME[c.id]}{was !== undefined && was !== c.count && <small> (was {was})</small>}<label>{c.ok ? "within" : "over"} the limit of <Num label={`Limit: ${NAME[c.id]}, percent`} value={targets[c.id]} min={0} max={100} onChange={(n) => onTarget({ [c.id]: n })} />%</label></span></li>;
        })}</ul>
        <Dots r={r} picked={picked} onPick={onPick} />
      </div>
    </section>
  );
}

function Dots({ r, picked, onPick }: { r: Rehearsal; picked: string | null; onPick: (ref: string) => void }) {
  const refs = Object.keys(r.cases);
  const box = useRef<HTMLDivElement>(null);
  const hit = (e: React.MouseEvent) => { const id = (e.target as HTMLElement).dataset.ref; if (id) onPick(id); };
  return (
    <div className="field">
      <div className="dots" ref={box} onClick={hit} role="img" aria-label={`400 customers: ${(Object.keys(OUTCOME) as Outcome[]).map((k) => `${r.count[k]} ${OUTCOME[k]}`).join(", ")}`}>
        {refs.map((id) => <i key={id} data-ref={id} title={`${id}: ${OUTCOME[r.cases[id].outcome]}`} className={`${r.cases[id].outcome}${id === picked ? " on" : ""}`} />)}
      </div>
      <p className="hint">Each square is one customer. Press one to see what happened.</p>
      <p className="legend">{(["ok", "twice", "nothing", "late", "unreachable"] as Outcome[]).filter((k) => r.count[k]).map((k) => <span key={k}><i className={k} />{r.count[k]} {OUTCOME[k]}</span>)}</p>
    </div>
  );
}

function Causes({ r, picked, onPick, onFix }: { r: Rehearsal; picked: string | null; onPick: (ref: string) => void; onFix: (f: NonNullable<Cause["fix"]>) => void }) {
  const [at, setAt] = useState(0);
  return (
    <section className="causes"><h2>{r.go ? "What is left" : "Why it goes wrong"}</h2>
      {!r.causes.length && <p>Every customer got one message in time.</p>}
      <ol>{r.causes.map((c) => {
        const here = picked !== null && c.refs.includes(picked);
        const fix = SAFEGUARDS.find((s) => s.id === c.fix);
        return (
          <li key={c.outcome + c.cause} className={`${c.outcome}${here ? " here" : ""}`}>
            <p><b>{c.refs.length}</b> {OUTCOME[c.outcome]}. {c.text}</p>
            <div className="row">
              <button onClick={() => { const n = here ? (c.refs.indexOf(picked!) + 1) % c.refs.length : at % c.refs.length; setAt(n); onPick(c.refs[n]); }}>{here && c.refs.length > 1 ? "See another customer" : "See one customer"}</button>
              {fix && !r.options[fix.id] && <button className="fix" onClick={() => onFix(fix.id)}>{fix.name}</button>}
              {c.fix === "fallback_after" && <button className="fix" onClick={() => onFix("fallback_after")}>Compare waiting times</button>}
              {!c.fix && <small>No setting changes this.</small>}
            </div>
          </li>
        );
      })}</ol>
    </section>
  );
}

const LANE = { you: "Your integration", provider: "Provider", phone: "Phone", stranger: "A stranger" };
function Trace({ id, c, text }: { id: string; c: Case; text?: Cause }) {
  const start = c.events[0].at;
  const bad = new Set(["timeout", "fallback", "forged callback", "gave up", "same callback again"]);
  return (
    <section id="trace" className="trace">
      <h2>Customer {id} {OUTCOME[c.outcome]}</h2>
      {text && <p>{text.text}</p>}
      <div className="lanes" role="table" aria-label="What happened, in order">
        <div className="head" role="row"><span role="columnheader">Second</span><span role="columnheader">{LANE.you}</span><span role="columnheader">{LANE.provider}</span><span role="columnheader">{LANE.phone}</span></div>
        {c.events.map((e, i) => (
          <div role="row" key={i} className={`ev ${e.who}`}>
            <time role="cell">{(e.at - start).toFixed(1)}</time>
            <p role="cell" className={e.what === "arrived" ? "arrived" : bad.has(e.what) ? "hot" : ""}><small>{LANE[e.who]}</small>{say(e)}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

function Waits({ rows, now, allOn, onUse }: { rows: Wait[]; now: number; allOn: boolean; onUse: (w: number) => void }) {
  return (
    <div className="scroll"><table className="waits">
      <thead><tr><th>Wait</th><th>Twice</th><th>Nothing</th><th>Late</th><th>Result</th><th><span className="hide">Use it</span></th></tr></thead>
      <tbody>{rows.map((w) => (
        <tr key={w.wait} className={w.wait === now ? "now" : ""}>
          <td>{w.wait} s</td>{(["twice", "nothing", "late"] as const).map((k) => <td key={k} className={w.ok[k] ? "" : "over"}>{w[k]}</td>)}
          <td><b className={w.go ? "pass" : "over"}>{w.go ? "passes" : "fails"}</b></td>
          <td>{w.wait === now ? "in use" : <button onClick={() => onUse(w.wait)} aria-label={`Use this wait: ${w.wait} seconds`}>Use this wait</button>}</td>
        </tr>))}</tbody>
    </table>{!rows.some((w) => w.go) && <p className="note">{allOn ? "No wait meets the limits with these faults. The limits, or the faults, have to change." : "No wait is enough by itself. Switch on the fixes first."}</p>}</div>
  );
}

function Handoff({ r }: { r: Rehearsal }) {
  const text = useMemo(() => handoff(r), [r]);
  const [said, setSaid] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch { setSaid("The browser did not allow copying. Select the text instead."); }
  };
  return (
    <section className="handoff"><h2>What the customer's team gets</h2>
      <p>Made from the rehearsal as it stands now. It says what was tested, how the integration is set, and what to watch.</p>
      <div className="row"><button className="fix" onClick={copy}>Copy the handoff sheet</button><span role="status">{said}</span></div>
      <pre>{text}</pre>
    </section>
  );
}
