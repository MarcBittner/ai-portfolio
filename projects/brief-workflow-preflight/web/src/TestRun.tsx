import type { BreakMode, Exposure, Run } from "./core/dryrun";
import { list } from "./core/rules";
import { kindOf } from "./core/nodes";
import type { Brief, Setup, Workflow } from "./core/types";

export interface TestOptions {
  answer: "yes" | "no" | "none";
  breakNode: string;
  breakMode: BreakMode;
}

export function Marked({ text, exposed }: { text: string; exposed: Exposure[] }) {
  const words = exposed.map((e) => e.text).filter(Boolean).sort((a, b) => b.length - a.length);
  if (!words.length) return <>{text}</>;
  const split = new RegExp(`(${words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return <>{text.split(split).map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part))}</>;
}

function exposureLines(run: Run, client: string): string[] {
  const given = run.steps.flatMap((s) => {
    const fields = s.exposed.filter((e) => e.kind === "field").map((e) => e.what);
    return fields.length ? [`${s.node} gave ${list(fields)} to a tool or reader not cleared for it`] : [];
  });
  const others = run.steps.flatMap((s) => s.exposed).filter((e) => e.kind === "client").map((e) => `${e.what}'s work was used for ${client}`);
  return [...new Set([...given, ...others])];
}

interface Props {
  wf: Workflow;
  setup: Setup;
  brief: Brief;
  options: TestOptions;
  run: Run | null;
  busy: boolean;
  /** Something was changed after the run that is shown. */
  stale: boolean;
  error: string;
  onBrief(b: Brief): void;
  onOptions(o: TestOptions): void;
  onRun(): void;
}

export default function TestRun({ wf, setup, brief, options, run, busy, stale, error, onBrief, onOptions, onRun }: Props) {
  const choices = new Map<string, string[]>();
  for (const n of wf.nodes) {
    const form = n.parameters.formFields as { values?: { fieldLabel?: string; fieldOptions?: { values?: { option: string }[] } }[] } | undefined;
    for (const f of Array.isArray(form?.values) ? form.values : []) if (f.fieldLabel && Array.isArray(f.fieldOptions?.values)) choices.set(f.fieldLabel, f.fieldOptions.values.map((o) => o.option));
  }
  const breakable = wf.nodes.filter((n) => kindOf(n) === "service" && !n.disabled).map((n) => n.name);
  const exposed = run ? [...run.steps.flatMap((s) => s.exposed), ...run.emails.flatMap((e) => e.exposed)] : [];
  const client = brief[setup.clientField] || "this client";
  const flagged = run?.emails.some((e) => e.flags.length) ?? false;
  const input = (name: string) =>
    choices.has(name) ? (
      <select value={brief[name] ?? ""} onChange={(e) => onBrief({ ...brief, [name]: e.target.value })}>
        {[...new Set([...choices.get(name)!, brief[name] ?? ""])].map((o) => <option key={o}>{o}</option>)}
      </select>
    ) : (
      <input value={brief[name] ?? ""} onChange={(e) => onBrief({ ...brief, [name]: e.target.value })} />
    );

  return (
    <section className="panel run" aria-labelledby="run-title">
      <h2 id="run-title">Test run</h2>
      <p className="hint">Runs the steps on one test brief. No real tool is called and nothing is sent. A test model or plain rules write the drafts, and each draft says which.</p>
      <div className="controls">
        {[...choices.keys()].map((name) => <label key={name}>{name}{input(name)}</label>)}
        <label>
          Account lead
          <select value={options.answer} onChange={(e) => onOptions({ ...options, answer: e.target.value as TestOptions["answer"] })}>
            <option value="yes">says yes</option>
            <option value="no">says no</option>
            <option value="none">does not answer</option>
          </select>
        </label>
        <label>
          Break a step
          <select value={options.breakNode} onChange={(e) => onOptions({ ...options, breakNode: e.target.value })}>
            <option value="">none</option>
            {breakable.map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
        {options.breakNode && (
          <label>
            How it breaks
            <select value={options.breakMode} onChange={(e) => onOptions({ ...options, breakMode: e.target.value as BreakMode })}>
              <option value="key-expired">key expired (401)</option>
              <option value="timeout-once">times out once</option>
            </select>
          </label>
        )}
        <button className="primary" onClick={onRun} disabled={busy}>{busy ? "Running…" : "Run the test"}</button>
      </div>
      <details>
        <summary>Edit the test brief</summary>
        <p className="hint">Use invented values: the text of the prompt goes to this server and, if one is connected, to the test model.</p>
        <div className="brief">{Object.keys(brief).filter((n) => !choices.has(n)).map((name) => <label key={name}>{name}{input(name)}</label>)}</div>
      </details>

      <div aria-live="polite">
        {busy && run && <p className="note wait">Running. The result below is from the run before.</p>}
        {!busy && run && stale && <p className="note wait">You changed something after this run. Press Run the test for a new result.</p>}
        {error && <p className="note bad">{error}</p>}
        {run && (
          <>
            <p className={`outcome ${run.end === "finished" ? (exposed.length || flagged ? "bad" : "good") : "held"}`}>
              <strong>{{ finished: "Finished without an error.", stopped: "Stopped.", waiting: "Waiting." }[run.end]}</strong>{" "}
              {run.end !== "finished" && `${run.endNote} `}
              {run.emails.length ? `${run.emails.length} message${run.emails.length > 1 ? "s" : ""} would go outside the agency.` : "Nothing would go outside the agency."}
            </p>
            {exposed.length > 0 && (
              <ul className="exposed">{exposureLines(run!, client).map((e) => <li key={e}>{e}</li>)}</ul>
            )}
            {run.emails.map((m, i) => (
              <article className="mail" key={i}>
                <header>{m.node}<span> to {m.to || "an outside service"}</span></header>
                <pre><Marked text={m.body} exposed={m.exposed} /></pre>
                {m.flags.map((f) => <p className="note bad" key={f}>{f}</p>)}
              </article>
            ))}
            <ol className="steps">
              {run.steps.map((s, i) => (
                <li key={i} className={s.exposed.length ? "bad" : s.status}>
                  <div>
                    <strong>{s.node}</strong>
                    <span className="state">{s.status === "ok" ? (s.attempts > 1 ? `done on try ${s.attempts}` : "done") : s.status}</span>
                  </div>
                  {s.source && <p className="source">{s.source}</p>}
                  {[...new Set(s.notes)].map((n) => <p key={n} className="hint">{n}</p>)}
                  {s.sent && (
                    <details open={s.exposed.length > 0 && !run.emails.some((e) => e.node === s.node)}>
                      <summary>What {s.tool ?? "the tool"} is given</summary>
                      <pre><Marked text={s.sent} exposed={s.exposed} /></pre>
                    </details>
                  )}
                </li>
              ))}
            </ol>
          </>
        )}
      </div>
    </section>
  );
}
