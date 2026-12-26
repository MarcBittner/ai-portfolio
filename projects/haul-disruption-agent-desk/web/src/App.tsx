import { type FormEvent, type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { ask, type Evals, Gone, type Judged, type Plan, type Role, type Site, type Visit } from "./api";
import { factText, parked, plural, stage, tonnes } from "./view";

const KEY = "haul-desk-visit";
const remembered = () => { try { return sessionStorage.getItem(KEY) ?? ""; } catch { return ""; } };
const remember = (id: string) => { try { sessionStorage.setItem(KEY, id); } catch { /* the page works without it */ } };

export function App() {
  const [site, setSite] = useState<Site>();
  const [visit, setVisit] = useState<Visit>();
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState("none");
  const [role, setRole] = useState<Role>("dispatcher");
  const [text, setText] = useState("");
  const [evals, setEvals] = useState<Evals>();
  const working = useRef(false);

  const act = useCallback(async (work: () => Promise<void>) => {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    setProblem("");
    try {
      await work();
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      working.current = false;
      setBusy(false);
    }
  }, []);

  const fresh = useCallback(async () => {
    const made = await ask<Visit>("visits", "", {});
    remember(made.visit);
    setVisit(made);
  }, []);
  const load = useCallback(() => act(async () => {
    setSite(await ask<Site>("site"));
    const id = remembered();
    if (!id) return fresh();
    try {
      setVisit(await ask<Visit>("visit", id));
    } catch (e) {
      if (!(e instanceof Gone)) throw e;
      await fresh();
    }
  }), [act, fresh]);
  useEffect(() => { void load(); }, [load]);

  const running = visit?.run?.status === "running";
  useEffect(() => {
    if (!running || !visit) return;
    let live = true;
    const timer = setInterval(() => {
      ask<Visit>("visit", visit.visit).then((v) => { if (live) { setVisit(v); setProblem(""); } }, (e: Error) => live && setProblem(e.message));
    }, 250);
    return () => { live = false; clearInterval(timer); };
  }, [running, visit?.visit]);

  if (!site || !visit)
    return (
      <>
        <h1>Haul disruption agent desk</h1>
        {problem ? <p className="problem" role="alert">{problem} <button onClick={load}>Try again</button></p> : <p>Loading the shift...</p>}
      </>
    );

  const post = (path: string, body: object) => act(async () => setVisit(await ask<Visit>(path, visit.visit, body)));
  const start = () => post("runs", { fault });
  const add = (line: string) => act(async () => { setVisit(await ask<Visit>("lines", visit.visit, { text: line })); setText(""); });
  const run = visit.run, result = run?.result, plan = result?.plan, at = stage(visit);
  const idle = Object.values(visit.positions).filter((u) => u === "S3").length;
  const units = [...site.shovels.map((s) => s.id), "parked"];
  const before = parked(visit.positions, units), after = plan && parked(plan.assign, units);
  const radius = result?.rules.exclusion_m;

  const askButton = (label: string) => <button className="primary" disabled={busy || running} onClick={start}>{label}</button>;
  const banner: Record<typeof at, ReactNode> = {
    start: <><h2>S3 has stopped. Where do its {plural(idle, "truck")} go now?</h2><p>The crusher needs ore. A blast at 14:30 closes a road, and too much clay stops the crusher.</p>{askButton("Ask the agent")}</>,
    running: <h2>The agent is working...</h2>,
    stopped: <><h2>The agent stopped after {plural(run?.steps.length ?? 0, "step")}.</h2><p>{run?.error} The finished steps are saved. Resume keeps them and goes on with the next one.</p><button className="primary" disabled={busy} onClick={() => post(`runs/${run!.id}/resume`, {})}>Resume</button></>,
    failed: <><h2>The run failed.</h2><p>{run?.error}</p>{askButton("Ask the agent again")}</>,
    stale: <><h2>The log has a new line that this {run?.sent ? "order" : "plan"} does not know.</h2><p>{visit.lines.at(-1)!.at} "{visit.lines.at(-1)!.text}"</p>{askButton("Ask the agent again")}</>,
    question: (
      <>
        <h2>{result?.open_lines.length === 1 ? "One log line needs you" : `${result?.open_lines.length} log lines need you`} before the plan can be approved.</h2>
        {result?.open_lines.map((o) => (
          <div className="ask" key={o.line}>
            <p>{o.at} "{o.text}" {o.assets.length
              ? `It names ${o.assets.join(" and ")}, but does not clearly say whether ${o.assets.length > 1 ? "they" : "it"} can work.`
              : "It sounds like trouble, but names no truck, loading unit or road of this mine. If something is out, write a log line below that names it."}</p>
            <div className="row">
              <button disabled={busy} onClick={() => post(`runs/${run!.id}/answer`, { line: o.line, value: "fine" })}>Changes nothing</button>
              {o.assets.length > 0 && <button disabled={busy} onClick={() => post(`runs/${run!.id}/answer`, { line: o.line, value: "out" })}>Take {o.assets.join(" and ")} out</button>}
            </div>
          </div>
        ))}
      </>
    ),
    none: <><h2>There is no safe plan with what is left.</h2><p>No split of the trucks keeps the clay limit on open roads. Call the shift supervisor.</p></>,
    ready: (
      <>
        <h2>The plan is ready: {plan && (plan.ore ? `${tonnes(plan.ore)} of ore` : `no ore for the crusher, ${tonnes(plan.waste)} of waste`)} by {result?.to}. Trucks that change place: {plan?.moves.length}.</h2>
        <form className="row" onSubmit={(e) => { e.preventDefault(); void post(`runs/${run!.id}/approve`, { role }); }}>
          <label>You are the <select value={role} onChange={(e) => setRole(e.target.value as Role)}><option value="dispatcher">dispatcher</option><option value="supervisor">shift supervisor</option></select></label>
          <button className="primary" disabled={busy}>Approve the plan</button>
        </form>
      </>
    ),
    sent: <><h2>Order recorded at {run?.sent?.at} by the {run?.sent?.role === "supervisor" ? "shift supervisor" : "dispatcher"}.</h2><p>{run?.sent?.moves.length ? run.sent.moves.map((m) => `${m.truck} to ${m.to}`).join(", ") : "No truck changes place"}. No dispatch system is connected to this demo.</p>{askButton("Ask the agent again")}</>,
  };

  return (
    <>
      <header>
        <div>
          <h1>Haul disruption agent desk</h1>
          <p>For the dispatcher of an open pit mine. When a shovel stops, an agent collects the facts and proposes where the trucks go. Code checks each fact and the plan. A person approves.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={() => act(async () => { setFault("none"); setRole("dispatcher"); setText(""); setEvals(undefined); await fresh(); })}>Reset sample data</button>
      </header>

      <section className={`banner ${at}`} aria-live="polite">
        <small>{visit.now}, day shift</small>
        {banner[at]}
        {problem && <p className="problem" role="alert">{problem}</p>}
        <div className="fault">
          <label>Make something go wrong in the next run: <select value={fault} disabled={busy || running} onChange={(e) => setFault(e.target.value)}>{site.faults.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}</select></label>
          {!["start", "stale", "sent", "failed"].includes(at) && <button disabled={busy || running} onClick={start}>Run again</button>}
        </div>
      </section>

      {result && (
        <section>
          <h2>{plan ? `The plan from ${result.from} to ${result.to}` : `What is known from ${result.from} to ${result.to}`}</h2>
          {plan && (
            <>
              <div className="scroll">
                <table className="options">
                  <thead><tr><th>Option</th><th className="n">Ore to crusher</th><th className="n">Waste</th><th className="n">Highest clay</th><th className="wide">Check</th></tr></thead>
                  <tbody>
                    <Option name="The agent's plan" judged={plan} own />
                    {result.alternatives.map((a) => <Option key={a.name} name={a.name} judged={a} />)}
                  </tbody>
                </table>
              </div>
              <div className="units">
                {units.filter((u) => u !== "parked" || after!.parked.length).map((u) => {
                  const s = site.shovels.find((x) => x.id === u);
                  return (
                    <div key={u} className={result.out.includes(u) ? "off" : ""}>
                      <h3>{u === "parked" ? "Parked" : u} <small>{result.out.includes(u) ? "down" : s && `${s.material}${s.clay ? `, ${s.clay}% clay` : ""}`}</small></h3>
                      <p>{after![u].length ? after![u].map((t) => <span key={t} className={plan.moves.some((m) => m.truck === t) ? "truck moved" : "truck"}>{t}</span>) : "no trucks"}</p>
                    </div>
                  );
                })}
              </div>
              <Working site={site} plan={plan} />
              <p className="hint">Orange trucks change place. {result.out.filter((o) => o.startsWith("T")).length > 0 && `Out of work: ${result.out.filter((o) => o.startsWith("T")).join(", ")}. `}
                {plan.timeline.map((t) => t.roads.S1 && `${t.from} to ${t.to}: S1 hauls on ${t.roads.S1}.`).filter(Boolean).join(" ")}
                {plan.by_choice && " Ramp B stays unused by choice: a slower S1 keeps the clay down."} {plan.waits.join(" ")}</p>
            </>
          )}
          {result.closures.map((c) => <p key={c.road + c.why}><b>{c.road} is closed from {c.from} to {c.to}</b> ({c.why}).</p>)}
          {result.notes.map((n) => <p key={n}>{n}</p>)}
          {radius && <p className="hint">Rule used: {radius.doc} revision {radius.revision}, "{radius.quote}".{radius.passed_over.map((o) => ` Revision ${o.revision} says ${o.value} m. It came first in the search, but it is superseded.`)}</p>}
        </section>
      )}

      <div className="columns">
        <section>
          <h2>Shift log</h2>
          <ol className="log">
            {visit.lines.map((l) => {
              const facts = result?.facts.filter((f) => f.line === l.number) ?? [];
              const waiting = result?.open_lines.some((o) => o.line === l.number);
              const unread = !!run && l.number > run.lines;
              return (
                <li key={l.number}>
                  <span><b>{l.at}</b> {l.text}</span>
                  {facts.map((f) => <em key={f.asset}>{factText(f)}</em>)}
                  {waiting && <em className="warn">asks you</em>}
                  {unread && <em className="warn">not read yet</em>}
                </li>
              );
            })}
          </ol>
          <form className="row" onSubmit={(e) => { e.preventDefault(); void add(text); }}>
            <input aria-label="New log line" placeholder="Write a log line, for example: Ramp C closed until 14:15" maxLength={200} value={text} onChange={(e) => setText(e.target.value)} />
            <button disabled={busy || running || !text.trim()}>Add to log</button>
          </form>
          <button className="radio" disabled={busy || running} onClick={() => add("T02 tagged out, steering warning.")}>Radio call: T02 tagged out</button>
          <p className="hint">{site.model ? "A model is asked to read the log, without the known crew names. If it fails, fixed rules read it." : "No model is connected here, so fixed rules read the log."} The tag shows the newest state that counts.</p>
        </section>

        <section>
          <h2>What the agent did</h2>
          {!run && <p className="hint">Nothing yet. Each step will be listed here with what came back.</p>}
          <ol className="steps">
            {run?.steps.map((s) => (
              <li key={s.key} className={s.state}>
                <b>{s.title}</b> <small>{s.ms} ms{run.steps.some((x) => x.attempt > 1) && (s.attempt > 1 ? ", after the resume" : ", kept from before the stop")}</small>
                <p>{s.note}</p>
                {s.key === "facts" && result?.dropped.map((d) => <p key={d} className="refused">Refused: {d}</p>)}
              </li>
            ))}
          </ol>
          {result && <p className="hint">From these facts code works out the plan and a second piece of code checks it. No model takes part in that.</p>}
        </section>
      </div>

      <section>
        <h2>How well is the log read?</h2>
        <p className="hint">20 labelled log lines. An unclear line that is put to a person is fine. A wrong fact is not.</p>
        <button disabled={busy} onClick={() => act(async () => setEvals(await ask<Evals>("evals", visit.visit, {})))}>Run the test set</button>
        {evals && (
          <>
            <p className="score"><b>{evals.totals.right} right</b>, <b>{evals.totals.asked} put to a person</b>, <b>{evals.totals.wrong} wrong</b>. Read by: {evals.by.toLowerCase()}, in {evals.ms} ms.{evals.dropped > 0 && ` ${evals.dropped} facts refused by the check.`}</p>
            <div className="scroll">
              <table className="cases">
                <thead><tr><th>Log line</th><th>Should be</th><th>Read as</th><th>Result</th></tr></thead>
                <tbody>{evals.rows.map((r) => <tr key={r.text}><td>{r.text}</td><td data-label="Should be: ">{states(r.expected)}</td><td data-label="Read as: ">{r.grade === "asked" && !r.got.length ? "unclear" : states(r.got)}</td><td className={r.grade}>{r.grade === "asked" ? "put to a person" : r.grade}</td></tr>)}</tbody>
              </table>
            </div>
          </>
        )}
      </section>
      <footer>The mine, its people and its procedures are invented. The desk's clock moves two minutes with each new log line.</footer>
    </>
  );
}

const states = (list: [string, string, string | null][]) => list.map(([a, s, u]) => `${a} ${s}${u ? ` until ${u}` : ""}`).join(", ") || "no change";

/** The numbers behind the plan, so that the tonnes can be worked out by hand. */
function Working({ site, plan }: { site: Site; plan: Plan }) {
  const load = (unit: string) => Object.keys(plan.assign).filter((t) => plan.assign[t] === unit).reduce((sum, t) => sum + site.trucks[t], 0);
  const sizes = [...new Set(Object.values(site.trucks))].map((size) => {
    const those = Object.keys(site.trucks).filter((t) => site.trucks[t] === size);
    return `${those[0]} to ${those.at(-1)} carry ${size} t each`;
  });
  return (
    <details>
      <summary>How the tonnes are worked out</summary>
      <p>Tonnes an hour = tonnes on the trucks x 60 / minutes for one round trip, up to what the unit can load. The crusher takes up to {tonnes(site.crusher)} an hour. {sizes.join(", ")}. Queues are not counted.</p>
      <ul>
        {site.shovels.filter((s) => load(s.id)).map((s) => (
          <li key={s.id}><b>{s.id}:</b> {tonnes(load(s.id))} on its trucks. Round trip {s.routes.map(([road, mins]) => `${mins} min on ${road}`).join(", ")}. Loads up to {tonnes(s.rate)} an hour.</li>
        ))}
        {plan.timeline.map((t) => <li key={t.from}><b>{t.from} to {t.to}:</b> {tonnes(t.ore_rate)} of ore an hour, {t.clay.toFixed(1)}% clay.</li>)}
      </ul>
    </details>
  );
}

function Option({ name, judged, own }: { name: string; judged: Judged; own?: boolean }) {
  const tone = judged.faults.length ? "wrong" : "right";
  const verdict = judged.faults.length ? judged.faults.join(" ") : "passes";
  return (
    <tr className={own ? "own" : ""}>
      <td>{name}<span className={`phone ${tone}`}>{verdict}</span></td><td className="n">{tonnes(judged.ore)}</td><td className="n">{tonnes(judged.waste)}</td><td className="n">{judged.clay.toFixed(1)}%</td>
      <td className={`wide ${tone}`}>{verdict}</td>
    </tr>
  );
}
