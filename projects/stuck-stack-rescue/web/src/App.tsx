import { useEffect, useRef, useState } from "react";
import call from "./api";
import NextDeploy from "./NextDeploy";
import Paste from "./Paste";
import type { Action, Draft, Result, Sample, Templates } from "./types";
import { count, name, nextRounds, notAllowed, openRepairs, planSentence, shortReason, toggle, typeName, when } from "./view";

const LABEL: Record<Action, string> = {
  skip: "Skip", repair: "Repair", wait: "Wait", decide: "Look first", leave: "Leave alone",
};
const DONE: Partial<Record<Action, string>> = { repair: "Repaired", wait: "Waited", decide: "Looked at and repaired" };
const RESULT: Record<string, string> = {
  REFUSED: "AWS would refuse it", UPDATE_ROLLBACK_FAILED: "Would get stuck again", UPDATE_ROLLBACK_COMPLETE: "Would roll back",
  "DATA AT RISK": "Data at risk", "NOT READY": "Not ready",
};
const tone = (status: string) => (status === "UPDATE_ROLLBACK_COMPLETE" ? "good" : "bad");
const EMPTY: Draft = { skip: [], done: [] };

export default function App() {
  const [samples, setSamples] = useState<{ id: string; title: string }[]>([]);
  const [current, setCurrent] = useState("");
  const [events, setEvents] = useState("");
  const [templates, setTemplates] = useState<Templates>({});
  const [rounds, setRounds] = useState<Draft[]>([]);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");
  const [version, setVersion] = useState(0);
  const latest = useRef(0);
  const status = useRef<HTMLElement>(null);
  const head = useRef<HTMLElement>(null);
  const alert = useRef<HTMLParagraphElement>(null);

  /** Only the newest answer counts, so quick clicks cannot show an old one. */
  async function send<T>(work: () => Promise<T>, use: (t: T) => void) {
    const mine = ++latest.current;
    setBusy(true); setError(""); setCopied("");
    try {
      const out = await work();
      if (mine === latest.current) use(out);
    } catch (e) {
      if (mine === latest.current) setError((e as Error).message);
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }
  const show = (r: Result) => { setResult(r); setDraft({ skip: r.plan?.skip ?? [], done: [] }); };

  const open = (id: string) => send(async () => {
    const s = await call<Sample>(`/api/samples/${id}`);
    return { s, r: await call<Result>("/api/analyse", { events: s.events, templates: s.templates }) };
  }, ({ s, r }) => {
    setCurrent(id); setEvents(s.events); setTemplates(s.templates); setRounds([]); show(r);
    setVersion((v) => v + 1);
  });


  const own = () => {
    latest.current++;
    setCurrent("own"); setEvents(""); setTemplates({}); setRounds([]); setDraft(EMPTY); setResult(null);
    setError(""); setBusy(false); setVersion((v) => v + 1);
  };
  /** The address names the example, so Back and Reload keep the reader's place. */
  const go = (id: string) => (id === "own" ? own() : void open(id));
  const visit = (id: string) => { if (location.hash.slice(1) === id) go(id); else location.hash = id; };
  useEffect(() => {
    let follow = () => {};
    call<{ id: string; title: string }[]>("/api/samples").then((list) => {
      setSamples(list);
      follow = () => {
        const id = location.hash.slice(1);
        go(id === "own" || list.some((s) => s.id === id) ? id : list[0].id);
      };
      window.addEventListener("hashchange", follow);
      follow();
    }).catch((e: Error) => setError(e.message));
    return () => window.removeEventListener("hashchange", follow);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => { if (error) alert.current?.scrollIntoView({ block: "nearest" }); }, [error]);

  const read = (text: string, given: Templates) => {
    if (text !== events) setResult(null);
    return send(() => call<Result>("/api/analyse", { events: text, templates: given }), (r) => {
      setEvents(text); setTemplates(given); setRounds([]); show(r);
      requestAnimationFrame(() => head.current?.scrollIntoView({ block: "start" }));
    });
  };
  const change = (next: Draft) => {
    setDraft(next);
    void send(() => call<Result>("/api/analyse", { events, templates, rounds, draft: next }), setResult);
  };
  const dryRun = () => {
    const next = nextRounds(rounds, result?.rounds ?? [], draft);
    void send(() => call<Result>("/api/analyse", { events, templates, rounds: next }), (r) => {
      setRounds(next);
      if (r.rounds.at(-1)?.status === "REFUSED") setResult(r); else show(r);
      requestAnimationFrame(() => (status.current ?? head.current)?.scrollIntoView({ block: "nearest" }));
    });
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([result!.runbook], { type: "text/x-shellscript" }));
    const a = document.createElement("a");
    a.href = url; a.download = `rescue-${result!.stack}.sh`; a.click();
    URL.revokeObjectURL(url);
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(result!.command); setCopied("Copied"); }
    catch { setCopied("Copy failed, select the text"); }
  };

  const plan = result?.plan, last = result?.rounds.at(-1);
  const barred = result ? notAllowed(result.red, draft) : [];
  const waiting = result ? openRepairs(result.red, draft) : [];

  return (
    <main>
      <div className="intro">
        <strong className="brand">Stuck stack rescue</strong>
        <p>For whoever has to unblock a CloudFormation stack when an update fails and its rollback fails too. It reads the
          stack's events and says what to skip, what to repair first and which command to run.</p>
      </div>
      <nav className="row">
        {samples.map((s) => (
          <button key={s.id} className="tab" aria-pressed={current === s.id} onClick={() => visit(s.id)}>{s.title}</button>))}
        <button className="tab" aria-pressed={current === "own"} onClick={() => visit("own")}>Paste your own</button>
        <button className="quiet end" onClick={() => {
          if (!samples.length) location.reload(); else visit(current && current !== "own" ? current : samples[0].id);
        }}>
          Reset sample data</button>
      </nav>

      {error && <p role="alert" ref={alert}>{error}{!samples.length && <>{" "}
        <button className="quiet" onClick={() => location.reload()}>Try again</button></>}</p>}
      {current === "own" && <Paste key={version} events={events} templates={templates} result={result} busy={busy} onRead={read} />}

      {result && <>
        <header ref={head} aria-live="polite" className={result.plan ? "bad" : tone(result.state)}>
          <h1>{result.after ? "Dry run: " : ""}{result.stack} {plan ? "is stuck in" : result.after ? "would be in" : "is in"}{" "}
            <code>{result.state}</code></h1>
          {plan && <p className="lead">No deploy can go out until this is solved. {count(plan.red, "resource is", "resources are")}
            {" "}red. <strong>{planSentence(plan)}</strong></p>}
          {plan && !last && <p className="next">Press <strong>Dry run</strong> to see what AWS would do with this plan.</p>}
          {result.after && <p className="lead">The rollback would finish and the stack would accept updates again.{" "}
            {result.after.out_of_line.length ? "Production would run a mix of old and new, and the template would not match it."
              : "Everything would be back on the old release."}</p>}
          {result.advice && <p className="lead">{result.advice}</p>}
          {plan && result.cause && <p>
            Update started {when(result.started)}, stuck since {when(result.stopped)}. It began
            with <strong>{result.cause.logical}</strong> ({typeName(result.cause.type)}): {shortReason(result.cause.reason)}</p>}
        </header>

        {result.warnings.map((w) => <div key={w.text} className="warn"><p>{w.text}</p>{w.command && <pre>{w.command}</pre>}</div>)}

        {last && !result.after && <section ref={status} className={`verdict ${tone(last.status)}`} role="status">
          <strong>Dry run: {RESULT[last.status]}</strong>
          {last.status === "REFUSED" && <p>AWS would turn down the whole call and nothing would move:</p>}
          {last.status === "UPDATE_ROLLBACK_FAILED" && <p>The skipped ones would be settled, but the stack would stop again on:</p>}
          <ul>{[...last.errors, ...last.failed].map((e) => (
            <li key={e.token}><strong>{name(e.token).logical}</strong>: {e.why}</li>))}</ul>
          {last.status === "UPDATE_ROLLBACK_FAILED" && waiting.length > 0 && <p>Next: once {waiting.map((r) => r.logical).join(" and ")}{" "}
            is dealt with, tick its box below and press <strong>Dry run</strong> again.</p>}
        </section>}

        {plan && <div className="work">
          <section className="panel">
            <h2>Red resources</h2>
            {result.red.map((r) => (
              <article key={r.token} className={r.action}>
                <div className="row">
                  <span className={`tag ${r.action}`}>{LABEL[r.action]}</span>
                  <strong>{r.logical}</strong><small>{typeName(r.type)}{r.token.includes(".") ? `, in ${r.stack}` : ""}</small>
                </div>
                <p>{r.why} {r.how}</p>
                {r.changes.length > 0 && r.action !== "leave" && <p className="changes">
                  {r.changes.map((c) => <code key={c.setting}>{c.setting}: {c.old} → {c.new}</code>)}</p>}
                <details><summary>{r.reason.startsWith("Predicted:") ? "What AWS is expected to say" : "What AWS said"}</summary><p>{r.reason}</p></details>
                <div className="row">
                  <label><input type="checkbox" checked={draft.skip.includes(r.token)}
                    onChange={() => change({ skip: toggle(draft.skip, r.token), done: draft.done.filter((t) => t !== r.token) })} />
                    Put in skip list</label>
                  {DONE[r.action] && r.kind !== "no_events" && <label><input type="checkbox" checked={draft.done.includes(r.token)}
                    onChange={() => change({ done: toggle(draft.done, r.token), skip: draft.skip.filter((t) => t !== r.token) })} />
                    {DONE[r.action]}</label>}
                </div>
              </article>))}
          </section>

          <section className="panel command">
            <h2>The command</h2>
            <div className="row">
              <button className="quiet" onClick={() => change({ skip: plan.skip, done: draft.done })}>Use the plan</button>
              <button className="quiet" onClick={() => change({ skip: result.red.map((r) => r.token), done: [] })}>Skip everything red</button>
            </div>
            <pre>{result.command}</pre>
            {barred.length > 0 && <p>{count(barred.length, "resource", "resources")} in this list may not be skipped. Press Dry run to
              see why.</p>}
            {waiting.length > 0 && <p>Not done yet: {waiting.map((r) => r.logical).join(", ")}. The stack will stop there again.</p>}
            {plan.next_failures.length > 0 && <p>Expect a second round: {plan.next_failures.map((t) => name(t).logical).join(", ")}{" "}
              still points to something that was deleted. AWS only lets you skip it after it has failed too.</p>}
            {!plan.complete && <p>The plan is not complete. Deal with the points above first.</p>}
            <div className="row">
              <button disabled={busy} onClick={dryRun}>Dry run</button>
              <button className="quiet" onClick={copy}>{copied || "Copy command"}</button>
              <button className="quiet" disabled={barred.length > 0} onClick={download}>Download runbook</button>
            </div>
            <small>The dry run applies AWS's rules here in the app. Nothing is sent to AWS.</small>
          </section>
        </div>}

        {result.options.length > 0 && <section className="panel">
          <h2>The other ways out</h2>
          <div className="scroll"><table>
            <thead><tr><th>If you</th><th>Result</th><th>Skipped in total</th><th>What it means</th></tr></thead>
            <tbody>{result.options.map((o) => (
              <tr key={o.id} className={o.id === "plan" ? "chosen" : ""}><td data-label="If you"><strong>{o.title}</strong></td>
                <td data-label="Result"><span className={`tag ${tone(o.result)}`}>{RESULT[o.result] ?? o.result}</span></td>
                <td data-label="Skipped in total">{o.out_of_line ?? "-"}</td><td data-label="What it means">{o.text}</td></tr>))}</tbody>
          </table></div>
        </section>}

        {result.after && <NextDeploy key={`${version}-${rounds.length}`} events={events} templates={templates}
          rounds={rounds} after={result.after} />}
      </>}
      {!result && busy && <p>Reading the stack…</p>}
      <footer>{current === "own" ? "Nothing you paste is stored or sent to AWS." : "All stacks, accounts and events here are invented."}</footer>
    </main>
  );
}
