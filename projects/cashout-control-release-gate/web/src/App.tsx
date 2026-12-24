import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { Costs, RuleEditor } from "./Editor";
import { Bridge, Gates, Groups } from "./Evidence";
import type { Change, Ideas, Queue, Result, Rule, State } from "./types";
import { fromTyped, money, newRule, otherApprover, payload, toTyped, type Typed, VERDICT } from "./view";
import { WeekPanel } from "./WeekPanel";

type Draft = { id: string; title: string; pitch: string; change: Change };
type File_ = { name: string; text: string };

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [queue, setQueue] = useState<Queue | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [costs, setCosts] = useState<Typed | null>(null);
  const [file, setFile] = useState<File_ | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [ideas, setIdeas] = useState<Ideas | null>(null);
  const [approver, setApprover] = useState("");
  const [problem, setProblem] = useState("");
  const [refusal, setRefusal] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const [round, setRound] = useState(0);
  const top = useRef<HTMLDivElement>(null);

  const open = useCallback((s: State, n: number) => {
    const p = s.proposals[n];
    setDraft({ id: p.id, title: p.title, pitch: `${p.author}: ${p.pitch}`, change: { kind: "set", rule: p.rule } });
    setIdeas(null); setRefusal("");
  }, []);

  const start = useCallback(async () => {
    try {
      const s = await call<State>("/api/state");
      setState(s); setCosts(toTyped(s.defaults)); setProblem("");
      open(s, 0);
    } catch (e) { setProblem((e as Error).message); }
  }, [open]);
  useEffect(() => { void start(); }, [start]);

  // Every edit is measured again. Only the newest answer is shown.
  useEffect(() => {
    if (!state || !draft || !costs) return;
    const stop = new AbortController();
    const wait = setTimeout(async () => {
      const assumptions = fromTyped(costs);
      try {
        const [r, q] = await Promise.all([
          call<Result>("/api/evaluate", { change: payload(draft.change, state.signals), assumptions, csv: file?.text ?? null }, stop.signal),
          call<Queue>("/api/queue", { assumptions }, stop.signal)]);
        setResult(r); setQueue(q); setProblem("");
        if (r.live_version !== state.live) setState(await call<State>("/api/state", undefined, stop.signal));
      } catch (e) {
        if (!stop.signal.aborted) { setResult(null); setProblem((e as Error).message); }
      }
    }, 200);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [state, draft, costs, file, round]);

  // A new author needs a new approver. Otherwise the reader's own choice stays.
  const author = result?.author;
  useEffect(() => { if (author && state) setApprover(otherApprover(author, state.approvers)); }, [author, state?.live]);

  if (!state || !costs || !draft) return <main className="boot">{problem ? <p className="error">{problem} <button className="quiet" onClick={() => void start()}>Try again</button></p> : <p>Loading the evidence…</p>}</main>;

  const act = async (name: string, work: () => Promise<void>) => {
    setBusy(name); setNotice(""); setRefusal("");
    try { await work(); } catch (e) {
      setRefusal((e as Error).message);
      if (e instanceof ApiError && e.status === 409) { setState(await call<State>("/api/state").catch(() => state)); setRound((n) => n + 1); }
    } finally { setBusy(""); }
  };
  const edit = (change: Change) => { setDraft({ ...draft, change, pitch: "Edited here, so it is now yours. Someone else has to approve it." }); setIdeas(null); setNotice(""); setRefusal(""); };
  const load = (d: Draft) => { setDraft(d); setIdeas(null); setNotice(""); setRefusal(""); top.current?.scrollIntoView({ behavior: "smooth" }); };
  const suggest = () => act("suggest", async () => setIdeas(await call<Ideas>("/api/suggest", {
    change: payload(draft.change, state.signals), assumptions: fromTyped(costs), csv: file?.text ?? null })));
  const ship = () => act("ship", async () => {
    const s = await call<State>("/api/ship", { change: payload(draft.change, state.signals), assumptions: fromTyped(costs), stamp: result?.stamp, approver });
    setState(s); setIdeas(null); setNotice(`v${s.live} is live. Now run the next 7 days.`);
    setTimeout(() => document.getElementById("week")?.scrollIntoView({ behavior: "smooth" }), 50);
  });
  const run = (scenario: string) => act("run", async () => { setState(await call<State>("/api/week/run", { scenario })); setNotice(""); });
  const release = () => act("release", async () => setState(await call<State>("/api/week/release", {})));
  const reset = () => act("reset", async () => {
    const s = await call<State>("/api/reset", {});
    setState(s); setCosts(toTyped(s.defaults)); setFile(null); open(s, 0); setNotice("Sample data is back to the start.");
  });
  const takeFile = async (f: File | undefined) => {
    if (!f) return;
    setRefusal("");
    if (f.size > 3_500_000) { setRefusal("The file is larger than 3.5 MB. Use a shorter period."); return; }
    setFile({ name: f.name, text: await f.text() }); setIdeas(null);
  };
  const same = draft.change.kind === "set" && state.policy.some((r) => {
    const { text: _, ...rule } = r;
    return JSON.stringify(rule) === JSON.stringify((payload(draft.change, state.signals) as { rule: Rule }).rule);
  });
  const waiting = state.proposals.filter((p) => !p.in_live).length;

  return (
    <>
      <header>
        <strong>Cash-out control release gate</strong>
        <span>Rules live: v{state.live}</span>
        <button className="quiet" disabled={!!busy} onClick={() => void reset()}>Reset sample data</button>
      </header>
      <main>
        <div className="intro">
          <h1>{waiting ? `${["", "One", "Two", "Three"][waiting]} fraud rule change${waiting > 1 ? "s" : ""} waiting for release` : "No fraud rule changes waiting"}</h1>
          <p>For the person who answers for fraud losses and for real users blocked by mistake. Each rule change is replayed on past cash-outs before it may go live.</p>
          {queue && <p>Today's rules pay out <b>{money(queue.today.fraud_loss)}</b> of reward fraud a week and turn away <b>{queue.today.locked_out.toFixed(1)}</b> of
            every 1,000 cash-outs by real users.</p>}
        </div>

        <nav className="queue" aria-label="Changes waiting for release">
          {state.proposals.map((p, i) => {
            const v = queue?.verdicts.find((x) => x.id === p.id);
            return (
              <button key={p.id} aria-pressed={draft.id === p.id} onClick={() => { open(state, i); setNotice(""); }}>
                <span className="title">{p.title}</span>
                <span className="muted">{p.author}{v && !p.in_live ? `. Stops ${money(v.claimed)}` : ""}</span>
                {p.in_live ? <span className="tag live">Rule is live</span> : v && <span className={`tag ${v.verdict}`}>{VERDICT[v.verdict]}</span>}
              </button>
            );
          })}
        </nav>

        <div className="desk" ref={top}>
          <div className="evidence">
            <section className={`verdict ${same ? "live" : result?.verdict ?? ""}`} aria-live="polite">
              <p className="what">{draft.title}</p>
              <p className="pitch">{draft.pitch}</p>
              {same ? <><h2>Already live</h2><p>This is the rule as it runs now. Edit it to test a change.</p></>
                : result ? <><h2>{VERDICT[result.verdict]}</h2><p className="reason">{result.reason}</p></>
                  : <h2>{problem ? "Cannot judge this yet" : "Measuring…"}</h2>}
              {problem && <p className="error" role="alert">{problem}</p>}
              {refusal && <p className="error" role="alert">{refusal}</p>}
              {result && !same && result.verdict !== "ship" && draft.change.kind === "set" &&
                <button className="primary" disabled={!!busy} onClick={() => void suggest()}>{busy === "suggest" ? "Testing versions…" : "Find a version that passes"}</button>}
              {result && !same && result.verdict === "ship" && (result.stamp
                ? <div className="row approve">
                  <span>Written by <b>{result.author}</b></span>
                  <label>Approve as <select value={approver} onChange={(e) => setApprover(e.target.value)}>{state.approvers.map((a) => <option key={a}>{a}</option>)}</select></label>
                  <button className="primary" disabled={!!busy} onClick={() => void ship()}>Approve and ship</button>
                </div>
                : <p className="muted">Judged on your file. Only results on the sample data can be released here.</p>)}
              {notice && <p className="done" role="status">{notice}</p>}
              {ideas && <div className="ideas">
                <p className="muted"><b>{ideas.source === "model" ? "Language model" : "Rule search"}.</b> {ideas.note}</p>
                {ideas.ideas.map((x, i) => (
                  <div className="idea" key={i}>
                    <div><b>{x.text}</b><p>{x.idea ? `${x.idea} ` : ""}{x.reason}</p></div>
                    <button className={i === 0 ? "primary" : "quiet"} onClick={() => edit({ kind: "set", rule: x.rule })}>Use this version</button>
                  </div>
                ))}
                {ideas.rejected.map((x, i) => <p className="muted" key={i}>Turned down: {x.text}. {x.reason}</p>)}
              </div>}
            </section>
            {result && !same && <><Bridge result={result} /><Gates gates={result.gates} /><Groups result={result} /></>}
          </div>

          <aside>
            <RuleEditor change={draft.change} state={state} onChange={edit} />
            <Costs costs={costs} labels={state.labels} onChange={(c) => { setCosts(c); setIdeas(null); }} onDefaults={() => setCosts(toTyped(state.defaults))} />
            <section className="panel">
              <h2>Evidence</h2>
              {file
                ? <><p><b>{file.name}</b>{result && `: ${result.evidence.rows.toLocaleString("en-US")} cash-outs, ${result.evidence.judged.toLocaleString("en-US")} old enough to judge`}. The server reads it to judge the rule and does not store it.</p><button className="quiet" onClick={() => setFile(null)}>Back to the sample</button></>
                : <p>12 weeks of invented cash-outs{result && `, ${result.evidence.judged.toLocaleString("en-US")} of them old enough to judge`}.</p>}
              <label className="upload quiet">Use my own CSV<input type="file" accept=".csv,text/csv" onChange={(e) => { void takeFile(e.target.files?.[0]); e.target.value = ""; }} /></label>
              <p className="muted">Your file needs the same columns as the sample.</p>
              <a href="/api/sample.csv" download>Download the sample CSV</a>
            </section>
          </aside>
        </div>

        <WeekPanel state={state} busy={busy} onRun={(s) => void run(s)} onRelease={() => void release()}
          onFix={(r) => load({ id: "fix", title: `${r.name}, with a guard against broken phone IDs`, pitch: "Drafted from the failure. The rule stands down when the broken signal is past anything seen in 12 weeks. A farm that moves one phone across that many networks would slip past, so keep watching.", change: { kind: "set", rule: r } })} />

        <section>
          <div className="row spread"><h2>Rules live now (v{state.live})</h2>
            <button className="quiet" onClick={() => load({ id: "new", title: "New rule", pitch: "Yours to write.", change: { kind: "set", rule: newRule(state.policy) } })}>Write a new rule</button></div>
          <div className="scroll"><table className="stack"><tbody>
            {state.policy.map(({ text, ...r }) => (
              <tr key={r.id}><th scope="row">{r.name}</th><td>{text}</td>
                <td className="nowrap"><button className="link" onClick={() => load({ id: r.id, title: `Change: ${r.name}`, pitch: "A live rule, opened for editing.", change: { kind: "set", rule: r } })}>Edit</button>{" "}
                  <button className="link" onClick={() => load({ id: `${r.id}-off`, title: `Turn off: ${r.name}`, pitch: "Would we miss it?", change: { kind: "remove", rule_id: r.id } })}>Test turning it off</button></td></tr>
            ))}
          </tbody></table></div>
        </section>

        <section>
          <h2>Release log</h2>
          <div className="scroll"><table className="stack">
            <thead><tr><th>Version</th><th>Change</th><th>Written by</th><th>Approved by</th><th>Reason</th></tr></thead>
            <tbody>{[...state.versions].reverse().map((v) => (
              <tr key={v.n}><td><b>v{v.n}</b></td><td data-label="Change">{v.change}</td><td data-label="Written by">{v.author}</td><td data-label="Approved by">{v.approver}</td><td data-label="Reason">{v.reason}</td></tr>
            ))}</tbody>
          </table></div>
        </section>
      </main>
      <footer>All accounts, partners and amounts are invented. Visitors share one copy, so someone else may have changed it. Reset sample data starts it again.</footer>
    </>
  );
}
