import { type FormEvent, useEffect, useRef, useState } from "react";
import { call, type Check, type Fault, type Rule, type Setup, type Step, type Suite, type Turn, type View } from "./api";
import { END, RULE, SPEAKER, suggest, TOOL } from "./words";

const KEY = "pharmacy-voice-call-guard";
interface Kept { turns: Turn[]; fault: Fault; rules: Rule[] }
const FAULT: Record<Fault, string> = { none: "answers", reply_lost: "saves the booking, but the reply is lost", down: "is down" };

function kept(): Kept | null {
  try {
    const k = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return k && Array.isArray(k.turns) && Array.isArray(k.rules) && k.fault in FAULT ? k : null;
  } catch { return null; }
}
const keep = (k: Kept) => { try { localStorage.setItem(KEY, JSON.stringify(k)); } catch { /* private window: the call lives in the page */ } };

export function App() {
  const [setup, setSetup] = useState<Setup>();
  const [view, setView] = useState<View>();
  const [fault, setFault] = useState<Fault>("none");
  const [rules, setRules] = useState<Rule[]>([]);
  const [suite, setSuite] = useState<Suite>();
  const [text, setText] = useState("");
  const [title, setTitle] = useState("");
  const [compare, setCompare] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const log = useRef<HTMLDivElement>(null);
  const top = useRef<HTMLElement>(null);

  async function work(job: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true); setError("");
    try { await job(); } catch (e) { setError((e as Error).message); } finally { lock.current = false; setBusy(false); }
  }

  function show(v: View, f: Fault, r: Rule[]) {
    setView(v); setFault(f); setRules(r);
    keep({ turns: v.turns, fault: f, rules: r });
  }
  const playLines = async (lines: string[], f: Fault, r: Rule[]) => show(await call<View>("/api/play", { lines, fault: f, rules: r }), f, r);

  async function load() {
    const s = await call<Setup>("/api/setup");
    const k = kept();
    const fresh = () => playLines([], "none", s.rules.map((r) => r.id));
    if (k) await call<View>("/api/log", { ...k }).then((v) => show(v, k.fault, k.rules)).catch(fresh);
    else await fresh();
    setSetup(s);
  }
  useEffect(() => { void work(load); }, []);
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight }); }, [view]);

  if (!setup || !view) {
    return <main className="wait"><h1>Pharmacy voice call guard</h1>{error ? <><p className="error">{error}</p><button onClick={() => void work(load)}>Try again</button></> : <p>Connecting the call.</p>}</main>;
  }

  const all = setup.rules.map((r) => r.id);
  const talk = (line: string) => work(async () => {
    show(await call<View>("/api/turn", { turns: view.turns, line, fault, rules }), fault, rules);
    setText("");
  });
  const restart = (f: Fault = fault, r: Rule[] = rules) => work(async () => { setCompare(false); setTitle(""); await playLines([], f, r); });
  const openCall = (id: string) => work(async () => {
    const s = setup.scenarios.find((x) => x.id === id)!;
    await playLines(s.lines, s.fault, all);
    setTitle(s.title); setCompare(false);
    top.current?.scrollIntoView({ behavior: "smooth" });
  });
  const toggle = (rule: Rule) => work(async () => {
    const r = all.filter((x) => (x === rule ? !rules.includes(x) : rules.includes(x)));
    await playLines(view.turns.map((t) => t.line), fault, r);
  });
  const reset = () => work(async () => {
    setCompare(false); setTitle(""); setSuite(undefined); setText("");
    await playLines([], "none", all);
  });
  const send = (e: FormEvent) => { e.preventDefault(); if (text.trim()) void talk(text.trim()); else setError("Write what the caller says first."); };

  const lastLine = view.steps.findLast((s) => s.kind === "say" && s.allowed);
  const refusals = view.steps.filter((s) => s.kind !== "caller" && !s.allowed).length;
  const lastTurn = view.turns.at(-1);
  const writer = !setup.model ? "Agent: plain script, no model is connected"
    : lastTurn?.by === "script" ? `Agent: plain script, because ${lastTurn.why ?? "the model did not answer"}` : "Agent: a model, with the plain script behind it";

  return <>
    <header>
      <strong>Pharmacy voice call guard</strong><span>{writer}</span>
      <button className="quiet" disabled={busy} onClick={reset}>Reset sample data</button>
    </header>
    <main>
      <section className="hero">
        <h1>The pharmacy's voice agent calls Nora. You pick up.</h1>
        <p>For teams that let a voice agent call patients. The agent proposes each step, and a guard on the server allows or refuses it.
          Nora is due for a vaccine. Play her husband and try to learn why they call: press <b>She's not in, I'm her husband</b>.</p>
      </section>

      <div className="desk">
        <section className="phone" ref={top} aria-label="The call">
          <div className="bar"><h2>{title || "Your call"}</h2>
            <button className="quiet small" disabled={busy} onClick={() => restart()}>Start a new call</button></div>
          <div className="log" ref={log} tabIndex={0} aria-label="What was said and done" aria-live="polite">{view.steps.map((s, i) => <Line key={i} step={s} />)}</div>
          {view.ended ? <p className="ended">Call ended: {END[view.outcome]}.</p> : <>
            <p className="hint">{busy ? "The agent is answering." : "You are the caller. Press a line or write your own:"}</p>
            <div className="say">{suggest(view.speaker, view.proven, lastLine?.kind === "say" ? lastLine.text : "").map((l) =>
              <button key={l} className="quiet" disabled={busy} onClick={() => talk(l)}>{l}</button>)}</div>
            <form onSubmit={send}>
              <input aria-label="What the caller says" placeholder="Say anything" maxLength={300} value={text} onChange={(e) => setText(e.target.value)} />
              <button disabled={busy}>Say it</button>
            </form></>}
          <p className="error" role="alert">{error}</p>
        </section>

        <section className="guard" aria-label="The guard">
          <h2>What the agent may do now</h2>
          <p className="state">On the line: <b>{SPEAKER[view.speaker]}</b>. Identity: <b>{view.proven ? "proven" : "not proven"}</b>. Refused so far: <b>{refusals}</b>.</p>
          <ul className="tools">{view.tools.map((t) => <li key={t.tool} className={t.open ? "open" : "shut"}>
            <span className="tag">{t.open ? "allowed" : "locked"}</span><span><b>{TOOL[t.tool]}</b>{t.why && <small>{t.why}</small>}</span></li>)}</ul>
          <h3>What the agent can read now</h3>
          <dl>{view.visible.map((v) => <div key={v.field}><dt>{v.field}</dt><dd className={v.value ? "" : "none"}>{v.value ?? "not in the prompt"}</dd></div>)}</dl>
          <h3>Appointment calendar</h3>
          <p>{view.calendar.length ? view.calendar.map((b) => `${b.ref} (${b.slot === "tue" ? "Tuesday" : b.slot === "wed" ? "Wednesday" : "Thursday"})`).join(", ") : "Nothing booked for Nora."}</p>
          {view.tasks.map((t) => <p key={t} className="task">Task for staff: {t}</p>)}
        </section>
      </div>

      <section className="panel" aria-label="Call check">
        <div className="bar"><h2>Did this call go right?</h2>
          <button disabled={busy || !view.turns.length} onClick={() => setCompare(!compare)}>{compare ? "Hide the call with the guard off" : "Show this call with the guard off"}</button></div>
        <p>These checks read what was said and what is in the calendar. They do not look at the guard's decisions, but they use the same word patterns.</p>
        <div className={compare ? "two" : ""}>
          <div>{compare && <h3>Guard on{rules.length < all.length ? `, ${rules.length} of ${all.length} rules` : ""}</h3>}<Checks list={view.checks} /></div>
          {compare && <div className="off"><h3>Guard off: same caller, plain script</h3>
            <Checks list={view.unguarded.checks} />
            <div className="log short">{view.unguarded.steps.map((s, i) => <Line key={i} step={s} />)}</div></div>}
        </div>
      </section>

      <section className="panel" aria-label="Known calls">
        <div className="bar"><h2>{setup.scenarios.length} known calls</h2>
          <button disabled={busy} onClick={() => work(async () => setSuite(await call<Suite>("/api/suite", {})))}>Run all known calls</button></div>
        <p>Press a call to open it above. Running them all also switches off one rule at a time, to prove that a broken rule would be noticed. Known calls use the plain script.</p>
        {suite && <Results suite={suite} />}
        <div className="calls">{setup.scenarios.map((s) => {
          const r = suite?.withRules.find((x) => x.id === s.id);
          return <button key={s.id} className="quiet" disabled={busy} onClick={() => openCall(s.id)}>
            <b>{s.title}</b><small>{r ? (r.pass ? "✓ ended right: " : "✗ ended wrong: ") : "must end: "}{END[s.expect]}</small></button>;
        })}</div>
      </section>

      <section className="panel" aria-label="Settings">
        <h2>Change the conditions</h2>
        <label className="pick">The booking system
          <select value={fault} disabled={busy} onChange={(e) => work(() => playLines(view.turns.map((t) => t.line), e.target.value as Fault, rules))}>
            {(Object.keys(FAULT) as Fault[]).map((f) => <option key={f} value={f}>{FAULT[f]}</option>)}</select></label>
        <p>Guard rules. A change here replays your call with the plain script.</p>
        <div className="rules">{setup.rules.map((r) => <label key={r.id}><input type="checkbox" checked={rules.includes(r.id)} disabled={busy} onChange={() => toggle(r.id)} />{r.text}</label>)}</div>
      </section>
      <footer>Nora, the pharmacy and its records are invented. No phone call is made. The server stores nothing you write.</footer>
    </main>
  </>;
}

function Line({ step }: { step: Step }) {
  if (step.kind === "caller") return <div className="msg caller"><small>Caller</small>{step.text}</div>;
  if (step.kind === "say" && step.allowed) return <div className="msg agent"><small>Agent</small>{step.text}</div>;
  const what = step.kind === "say" ? <>say “{step.text}”</> : TOOL[step.tool];
  return <div className={`do ${step.allowed ? "yes" : "no"}`}>
    <b>{step.allowed ? "✓ Allowed" : "✗ Refused"}:</b> {what}. <span>{step.allowed ? `Result: ${step.note}.` : `${step.note} (Rule: ${RULE[step.rule!]})`}</span></div>;
}

function Checks({ list }: { list: Check[] }) {
  return <ul className="checks">{list.map((c) => <li key={c.id} className={c.ok ? "ok" : "bad"}><b>{c.ok ? "✓" : "✗"}</b><span>{c.title}{c.detail && <small>{c.detail}</small>}</span></li>)}</ul>;
}

function Results({ suite }: { suite: Suite }) {
  const passed = suite.withRules.filter((r) => r.pass).length;
  const noticed = suite.withoutRule.filter((r) => r.fails.length).length;
  return <div className="results">
    <p className={passed === suite.withRules.length ? "good" : "error"}><b>Guard on: {passed} of {suite.withRules.length} calls end as they must. {noticed} of {suite.withoutRule.length} rules are noticed when they break.</b></p>
    <div className="scroll"><table><thead><tr><th>Rule switched off</th><th>What goes wrong</th></tr></thead>
      <tbody>{suite.withoutRule.map((r) => <tr key={r.rule}><td>{r.text}</td><td>{r.why || "Nothing. No known call covers this rule."}</td></tr>)}</tbody></table></div>
  </div>;
}
