import { useCallback, useEffect, useRef, useState } from "react";
import { post, Refusal, save } from "./api";
import CallView, { Own } from "./CallView";
import { Desk, dollars, Draft, Feature, FRESH, inWords, list, nextStep, Read, restore, State } from "./lib";
import Version from "./Version";

const KEY = "read-each-call-once";
const IDEA: Feature = { name: "Call-back list", rule: "callback_wanted and not agreed_time" };
const MARK = { ready: "✓ can move", keeps: "✓ stays right", blocked: "✕ not yet", breaks: "✕ breaks", outside: "– stays out" };
const EXAMPLE = "Agent: Good morning, how can I help?\nCaller: The kitchen tap drips. What does a new one cost?\nAgent: Fitted, 210 dollars. You're booked for Friday at ten.\nCaller: Thanks. My card is 4242 4242 4242 4242.\nAgent: The payment went through.";
const jump = (id: string) => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }), 40);

export default function App() {
  const [state, setState] = useState<State>(FRESH);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [chosen, setChosen] = useState<number | "own">(1);
  const [own, setOwn] = useState<Own | null>(null);
  const [text, setText] = useState("");
  const [idea, setIdea] = useState<Feature>({ name: "", rule: "" });
  const [error, setError] = useState<{ at: string; text: string } | null>(null);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const [size, setSize] = useState({ calls_day: "18000", call_tokens: "1900" });
  const working = useRef(false);

  const keep = useCallback((next: State, got: Desk) => {
    setState(next);
    setDesk(got);
    setSize({ calls_day: String(next.calls_day), call_tokens: String(next.call_tokens) });
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* a full store only costs the reload */ }
  }, []);
  /** One change at a time: a second click while one is under way does nothing. */
  const act = useCallback(async (at: string, job: () => Promise<void>, doing = "Working.") => {
    if (working.current) return;
    working.current = true;
    setBusy(doing);
    setError(null);
    setNote("");
    try { await job(); } catch (e) { setError({ at, text: (e as Error).message }); }
    working.current = false;
    setBusy("");
  }, []);
  const show = useCallback(async (next: State) => { keep(next, await post<Desk>("/api/desk", next)); }, [keep]);
  /** Kept work is given up only when the server refuses it, not when the server is away. */
  const load = useCallback(() => {
    let kept = FRESH;
    try { kept = restore(localStorage.getItem(KEY)); } catch { /* storage closed */ }
    act("top", async () => { try { await show(kept); } catch (e) { if (kept === FRESH || !(e instanceof Refusal)) throw e; await show(FRESH); } });
  }, [act, show]);
  useEffect(load, [load]);

  const title = "Five teams pay a model to read the same phone call. Did the caller book?";
  if (!desk) return <main><h1>{title}</h1>{error ? <p className="error" role="alert">{error.text} <button className="link" onClick={load}>Try again</button></p> : <p className="dim">Loading the calls.</p>}</main>;

  const view = desk.draft ?? desk.live;
  const step = nextStep(desk, state.on);
  const said = (at: string) => error?.at === at && <p className="error" role="alert">{error.text}</p>;
  const wording = state.draft ?? state.live ?? desk.versions[1];
  const held = desk.draft?.broken.length ? desk.draft : null;
  const lost = held ? [...new Set(held.rows.flatMap((r) => (r.verdict === "breaks" ? r.lost : [])))].sort((a, b) => a - b) : [];
  const meaning = desk.meaning.length, misread = desk.apart.length - meaning;

  const attempt = (draft: Draft, call?: number) => act("top", async () => {
    await show({ ...state, draft });
    setOwn(null);
    setChosen((c) => call ?? (c === "own" ? 1 : c));
  });
  const release = () => act("top", async () => {
    const got = await post<{ state: State; desk: Desk }>("/api/release", state);
    keep(got.state, got.desk);
    setOwn(null);
    setChosen((c) => (c === "own" ? 1 : c));
  });
  const add = (f: Feature) => act("feature", async () => {
    await show({ ...state, features: [...state.features, { name: f.name.trim(), rule: f.rule }] });
    setIdea({ name: "", rule: "" });
    setOwn(null);
    setChosen((c) => (c === "own" ? 1 : c));
    jump("feature");
  });
  const withModel = (draft: Draft) => act("wording", async () => {
    const reads: Record<string, Read> = {}, left = desk.calls.map((c) => c.id);
    let missed = 0;
    await Promise.all([1, 2, 3, 4].map(async () => {
      for (let id = left.shift(); id !== undefined; id = left.shift()) {
        const got = await post<Own>("/api/read", { facts: draft.facts, sample: id });
        if (got.read.by === "model") reads[id] = got.read; else missed += 1;
        // A model that is gone would keep the reader waiting call after call.
        if (missed && !Object.keys(reads).length) break;
      }
    }));
    await show({ ...state, draft: { ...draft, reads } });
    const read = Object.keys(reads).length;
    setNote(read < desk.calls.length ? `The model answered for ${read} of 24 calls. The listed phrases read the rest.` : "The connected model read all 24 calls.");
  }, "The model is reading 24 calls.");
  const follow = () => {
    if (step.go === "read") attempt(desk.versions[1]);
    if (step.go === "release") release();
    if (step.go === "second") attempt(desk.versions[2], 9);
    if (step.go === "third") attempt(desk.versions[3], 9);
    if (step.go === "feature") add(IDEA);
  };
  const settle = (key: "calls_day" | "call_tokens", low: number, high: number) => {
    const typed = size[key].replace(/[, ]/g, ""), value = Number(typed);
    if (value === state[key] && typed) return;
    if (!typed || !Number.isInteger(value) || value < low || value > high) {
      setError({ at: "bill", text: `Use a whole number from ${low} to ${high.toLocaleString("en-US")}. It is still ${state[key].toLocaleString("en-US")}.` });
      setSize({ ...size, [key]: String(state[key]) });
      return;
    }
    act("bill", () => show({ ...state, [key]: value }));
  };
  const field = (key: "calls_day" | "call_tokens", low: number, high: number) => <input inputMode="numeric" value={size[key]} onChange={(e) => setSize({ ...size, [key]: e.target.value })} onBlur={() => settle(key, low, high)} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />;

  return (
    <main>
      <p className="kicker">For the person who owns the AI platform that every product team builds on</p>
      <h1>{title}</h1>
      <p className="lead">Each product team sends the whole call to a model with a prompt of its own. The company pays for five reads, and three teams report “booked” and do not agree. Here one shared read finds the facts, and each team keeps its own meaning as a short rule. Calls, teams, labels, prices and today’s answers are invented.</p>

      <div className="step" role="status">{busy ? <span>{busy}</span> : step.go ? <button onClick={follow}>{step.text}</button> : <b>{step.text}</b>}</div>
      {said("top")}
      {held ? <p className="verdict bad"><b>{held.label}: held.</b> It breaks {list(held.broken)}. {lost.length} {lost.length === 1 ? "call" : "calls"} would get worse: {lost.map((id) => <button key={id} className="link" onClick={() => setChosen(id)}>call {id}</button>)}</p>
        : !desk.draft && desk.bill.live !== null && view ? <p className="verdict"><b>{view.label}, in use:</b> {state.on.length} of 5 teams share one read of each call. The model bill is {dollars(desk.bill.live)} a day. With five own reads it is {dollars(desk.bill.today)}.</p>
        : view && <p className="verdict"><b>{view.label}, on trial:</b> on {meaning} of the {desk.apart.length} calls marked ≠ the teams mean different things by “booked”. That is fine, and it stays in their rules. On the other {misread} they differ only because a prompt misread the call.</p>}

      <CallView desk={desk} view={view} chosen={chosen} own={own} on={state.on} onChoose={setChosen} />

      {view && <section className="panel" id="teams">
        <h2>{desk.draft ? `Who can move to ${view.label.split(",")[0]}` : "Who is on the shared read"}</h2>
        <p>Tested on {desk.calls.length} calls with known answers. A team moves when it is right at least as often as with its own prompt, and does nothing it must never do. A team that already moved must not lose one call.</p>
        <table className="cards"><thead><tr><th>Team</th><th>Result</th><th>Its own prompt</th><th>Shared read</th><th>Its meaning, as a rule</th></tr></thead><tbody>
          {view.rows.map((r) => {
            const on = !desk.draft && (r.feature || state.on.includes(r.id));
            const waits = !desk.draft && !on;
            return <tr key={r.id}><th>{r.name}</th>
              <td className={r.verdict === "breaks" || r.verdict === "blocked" ? "bad" : ""}><b>{on ? "✓ on it" : waits && r.verdict === "ready" ? "– not moved" : MARK[r.verdict]}</b><small>{on && r.verdict === "keeps" ? "No call was lost" : r.why}</small></td>
              <td data-label="Its own prompt: ">{r.own ? `${r.own.right} of 24` : "none"}</td><td data-label="Shared read: ">{r.shared.right} of 24{r.shared.unsure.length > 0 && <small>{r.shared.unsure.length} unsure</small>}</td><td data-label="Rule: ">{inWords(r.rule)}</td></tr>;
          })}
        </tbody></table>
        <div className="actions">
          {desk.draft && !held && desk.draft.after.length > 0 && <button disabled={!!busy} onClick={release}>Release it</button>}
          {desk.draft && <button className="quiet" disabled={!!busy} onClick={() => act("top", () => show({ ...state, draft: null }))}>Drop this version</button>}
          {["1", "2", "3"].filter((n) => desk.versions[n].label !== view.label).map((n) => <button key={n} className="quiet" disabled={!!busy} onClick={() => attempt(desk.versions[n])}>Try version {n}</button>)}
          {state.live && <button className="quiet" disabled={!!busy} onClick={() => act("top", async () => save(JSON.stringify(await post("/api/contract", state), null, 2), "shared-read.json"))}>Download the version in use</button>}
        </div>
      </section>}

      <section className="money">
        <div><span>Model bill a day, five own reads</span><b>{dollars(desk.bill.today)}</b></div>
        {desk.bill.live !== null && <div><span>Now, with {state.on.length} teams moved</span><b>{dollars(desk.bill.live)}</b></div>}
        {desk.draft && !held && <div><span>After this release</span><b>{dollars(desk.draft.bill)}</b></div>}
        <div className="size"><label>Calls a day {field("calls_day", 1, 10_000_000)}</label><label>Tokens in a call {field("call_tokens", 50, 200_000)}</label></div>
        <p className="dim">Uses invented model prices. The sample calls are shorter than the call length set here.</p>
        <details><summary>How the bill is worked out</summary>
          <p>Each read costs (tokens in a call + prompt tokens) × price in, plus answer tokens × price out, times the calls a day. The bill adds the shared read, once a team uses it, and the own reads of the teams that have not moved.</p>
          <table className="cards"><thead><tr><th>Read</th><th>Prompt tokens</th><th>Price in, per million</th><th>Answer tokens</th><th>Price out, per million</th><th>Cost a day</th></tr></thead><tbody>
            {desk.bill.lines.map((b) => <tr key={b.id}><th>{b.name}</th><td data-label="Prompt tokens: ">{b.prompt.toLocaleString("en-US")}</td><td data-label="Price in, per million: ">${b.price_in.toFixed(2)}</td><td data-label="Answer tokens: ">{b.out}</td><td data-label="Price out, per million: ">${b.price_out.toFixed(2)}</td><td data-label="Cost a day: ">${b.day.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td></tr>)}
          </tbody></table>
        </details>
        {said("bill")}
      </section>

      {state.live && <section className="panel" id="feature">
        <h2>Build a new feature on the same read</h2>
        <p>Write a rule. It answers for every call at once, with no new prompt and no new read. From then on, a new version must keep it right too.</p>
        {view!.rows.filter((r) => r.feature).map((r, i) => {
          const yes = desk.calls.filter((c) => r.shared.answers[c.id]).map((c) => c.id);
          return <p key={r.id} className="verdict"><b>{r.name}</b> ({inWords(r.rule)}): yes on {yes.length} of 24 calls{yes.length ? ": " : ". "}{yes.map((id) => <button key={id} className="link" onClick={() => { setChosen(id); window.scrollTo({ top: 0, behavior: "smooth" }); }}>{id}</button>)} Right on {r.shared.right} of 24. Added to the bill: $0. <button className="link" disabled={!!busy} onClick={() => act("feature", () => show({ ...state, features: state.features.filter((_, n) => n !== i) }))}>Remove</button></p>;
        })}
        <div className="fields new"><label>Name<input value={idea.name} maxLength={40} onChange={(e) => setIdea({ ...idea, name: e.target.value })} /></label>
          <label>Rule, with and, or, not and brackets<input value={idea.rule} placeholder="price_given and not agreed_time" onChange={(e) => setIdea({ ...idea, rule: e.target.value })} /></label></div>
        <div className="tabs" role="group" aria-label="Add a fact to the rule">{wording.facts.map((f) => <button key={f.name} onClick={() => setIdea({ ...idea, rule: `${idea.rule}${idea.rule && !/[\s(]$/.test(idea.rule) ? " " : ""}${f.name} ` })}>{f.name}</button>)}</div>
        <div className="actions"><button disabled={!!busy || !idea.name.trim() || !idea.rule.trim()} onClick={() => add(idea)}>Answer for all 24 calls</button></div>
        {said("feature")}
      </section>}

      <section className="panel" id="wording">
        <h2>Change the shared read</h2>
        <p>Seven facts, asked once a call. A better wording for one team can break another, so every change is tested on all of them. You are editing: {wording.label}.</p>
        <Version from={wording} busy={!!busy} model={desk.model} onTry={(d) => { attempt(d); window.scrollTo({ top: 0, behavior: "smooth" }); }} onModel={withModel} />
        {note && <p className="flag">{note}</p>}
        {said("wording")}
      </section>

      <section className="panel">
        <h2>Read a call of your own</h2>
        <p>Start each line with “Agent:” or “Caller:”. Card numbers are taken out before anything reads the call. The server keeps no copy.{desk.model && " The connected model gets the text, so leave out real people."}</p>
        <textarea aria-label="Your call" rows={6} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="actions">
          <button disabled={!!busy || !text.trim()} onClick={() => act("own", async () => { setOwn(await post<Own>("/api/read", { facts: wording.facts, text, features: state.features })); setChosen("own"); window.scrollTo({ top: 0, behavior: "smooth" }); })}>Read my call</button>
          <button className="quiet" onClick={() => setText(EXAMPLE)}>Put in an example</button>
        </div>
        {said("own")}
      </section>
      <div className="actions"><button className="quiet" disabled={!!busy} onClick={() => act("top", async () => { await show(FRESH); setChosen(1); setOwn(null); setText(""); setIdea({ name: "", rule: "" }); window.scrollTo({ top: 0 }); })}>Reset sample data</button></div>
    </main>
  );
}
