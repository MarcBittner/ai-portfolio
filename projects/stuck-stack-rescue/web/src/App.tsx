import { useEffect, useRef, useState } from "react";
import call from "./api";
import NextDeploy from "./NextDeploy";
import Paste from "./Paste";
import type { Action, Draft, Result, Sample, Templates } from "./types";
import { name, nextRounds, openRepairs, planSentence, shortReason, toggle, typeName, when } from "./view";

const LABEL: Record<Action, string> = {
  skip: "Skip", repair: "Repair", wait: "Wait", decide: "Look first", leave: "Leave alone",
};
const DONE: Partial<Record<Action, string>> = { repair: "Repaired", wait: "Waited", decide: "Looked at and repaired" };
const RESULT: Record<string, string> = {
  REFUSED: "Refused by AWS", UPDATE_ROLLBACK_FAILED: "Stuck again", UPDATE_ROLLBACK_COMPLETE: "Rolled back",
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
  const [copied, setCopied] = useState(false);
  const [version, setVersion] = useState(0);
  const latest = useRef(0);
  const status = useRef<HTMLElement>(null);

  /** Only the newest answer counts, so quick clicks cannot show an old one. */
  async function send<T>(work: () => Promise<T>, use: (t: T) => void) {
    const mine = ++latest.current;
    setBusy(true); setError(""); setCopied(false);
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

  useEffect(() => {
    call<{ id: string; title: string }[]>("/api/samples").then((list) => { setSamples(list); return open(list[0].id); })
      .catch((e: Error) => setError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const own = () => {
    latest.current++;
    setCurrent("own"); setEvents(""); setTemplates({}); setRounds([]); setDraft(EMPTY); setResult(null);
    setError(""); setBusy(false); setVersion((v) => v + 1);
  };
  const read = (text: string, given: Templates) => send(
    () => call<Result>("/api/analyse", { events: text, templates: given }),
    (r) => { setEvents(text); setTemplates(given); setRounds([]); show(r); });
  const change = (next: Draft) => {
    setDraft(next);
    void send(() => call<Result>("/api/analyse", { events, templates, rounds, draft: next }), setResult);
  };
  const dryRun = () => {
    const next = nextRounds(rounds, result?.rounds ?? [], draft);
    void send(() => call<Result>("/api/analyse", { events, templates, rounds: next }), (r) => {
      setRounds(next);
      if (r.rounds.at(-1)?.status === "REFUSED") setResult(r); else show(r);
      requestAnimationFrame(() => status.current?.scrollIntoView({ block: "nearest" }));
    });
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([result!.runbook], { type: "text/x-shellscript" }));
    const a = document.createElement("a");
    a.href = url; a.download = `rescue-${result!.stack}.sh`; a.click();
    URL.revokeObjectURL(url);
  };
  const copy = () => navigator.clipboard?.writeText(result!.command).then(() => setCopied(true), () => setCopied(false));

  const plan = result?.plan, last = result?.rounds.at(-1);
  const waiting = result ? openRepairs(result.red, draft) : [];

  return (
    <main>
      <nav className="row">
        <strong className="brand">Stuck stack rescue</strong>
        {samples.map((s) => (
          <button key={s.id} className="tab" aria-pressed={current === s.id} onClick={() => open(s.id)}>{s.title}</button>))}
        <button className="tab" aria-pressed={current === "own"} onClick={own}>Paste your own</button>
        <button className="quiet end" onClick={() => open(current && current !== "own" ? current : samples[0]?.id ?? "parcel-map")}>
          Reset sample data</button>
      </nav>

      {error && <p role="alert">{error}</p>}
      {current === "own" && <Paste key={version} events={events} templates={templates} result={result} busy={busy} onRead={read} />}

      {result && <>
        <header className={result.plan ? "bad" : tone(result.state)}>
          <h1>{result.stack} {plan ? "is stuck in" : "is in"} <code>{result.state}</code></h1>
          {plan && <p className="lead">No deploy can go out until this is solved. {plan.red} resources are
            red. <strong>{planSentence(plan)}</strong></p>}
          {result.after && <p className="lead">The rollback is through in the dry run.{" "}
            {result.after.out_of_line.length ? "Production now runs a mix of old and new, and the template does not know it."
              : "Everything is back on the old release."}</p>}
          {result.advice && <p className="lead">{result.advice}</p>}
          {plan && result.cause && <p>
            Update started {when(result.started)}, stuck since {when(result.stopped)}. It began
            with <strong>{result.cause.logical}</strong> ({typeName(result.cause.type)}): {shortReason(result.cause.reason)}</p>}
        </header>

        {result.warnings.map((w) => <div key={w.text} className="warn"><p>{w.text}</p>{w.command && <pre>{w.command}</pre>}</div>)}

        {last && <section ref={status} className={`verdict ${tone(last.status)}`} role="status">
          <strong>Dry run: {RESULT[last.status]}</strong>
          {last.status === "REFUSED" && <p>The whole call is refused and nothing moves:</p>}
          {last.status === "UPDATE_ROLLBACK_FAILED" && <p>The skipped ones are settled, but the stack stops again on:</p>}
          <ul>{[...last.errors, ...last.failed].map((e) => (
            <li key={e.token}><strong>{name(e.token).logical}</strong>: {e.why}</li>))}</ul>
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
                <details><summary>What AWS said</summary><p>{r.reason}</p></details>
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
            {waiting.length > 0 && <p>Not done yet: {waiting.map((r) => r.logical).join(", ")}. The stack will stop there again.</p>}
            {plan.next_failures.length > 0 && <p>Expect a second round: {plan.next_failures.map((t) => name(t).logical).join(", ")}{" "}
              still points to something that was deleted. AWS only lets you skip it after it has failed too.</p>}
            {!plan.complete && <p>The plan is not complete. Deal with the points above first.</p>}
            <div className="row">
              <button disabled={busy} onClick={dryRun}>Dry run</button>
              <button className="quiet" onClick={copy}>{copied ? "Copied" : "Copy command"}</button>
              <button className="quiet" onClick={download}>Download runbook</button>
            </div>
            <small>The dry run applies AWS's rules here in the app. Nothing is sent to AWS.</small>
          </section>
        </div>}

        {result.options.length > 0 && <section className="panel">
          <h2>The other ways out</h2>
          <div className="scroll"><table>
            <thead><tr><th>If you</th><th>Result</th><th>Left out of line</th><th>What it means</th></tr></thead>
            <tbody>{result.options.map((o) => (
              <tr key={o.id} className={o.id === "plan" ? "chosen" : ""}><td><strong>{o.title}</strong></td>
                <td><span className={`tag ${tone(o.result)}`}>{RESULT[o.result] ?? o.result}</span></td>
                <td>{o.out_of_line ?? "-"}</td><td>{o.text}</td></tr>))}</tbody>
          </table></div>
        </section>}

        {result.after && <NextDeploy key={`${version}-${rounds.length}`} events={events} templates={templates}
          rounds={rounds} after={result.after} />}
      </>}
      {!result && busy && <p>Reading the stack…</p>}
      <footer>All stacks, accounts and events here are invented.</footer>
    </main>
  );
}
