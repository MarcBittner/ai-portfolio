import { useEffect, useRef, useState } from "react";
import * as api from "./api";
import Trace from "./Trace";
import type { Category, Definition, Option, Report, Runner, Sample, Step, Value, Version, Workspace } from "./types";
import { getAt, lineDiff, ordered, setAt, STEP_NAMES, STEPS, tagOf } from "./view";

const who = (step: Step, by: Report["answered_by"]) => ({
  read: by === "rules" ? "Model step, answered by rules" : "Language model", lookup: "Code: search", decide: "Code: rules",
  reply: "Model step, template in tests",
})[step];
const CELL = { ok: "right", fault: "at fault", carried: "carried", lucky: "lucky", given: "given" };

interface Props {
  sample: Sample; work: Workspace; live: Version; report: Report; runner: Runner; testing: boolean;
  picked?: string; setPicked: (id: string) => void;
  setDraft: (d: Definition) => void; save: (w: Workspace) => void; test: (r: Runner) => void; published: () => void;
}

export default function TestBench({ sample, work, live, report, runner, testing, picked, setPicked, setDraft, save, test, published }: Props) {
  const detail = useRef<HTMLDivElement>(null);
  const [options, setOptions] = useState<Option[]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const next = live.number + 1;
  const rows = ordered(report);
  const id = rows.some((r) => r.id === picked) ? picked! : rows[0].id;
  const row = rows.find((r) => r.id === id)!;
  const old = report.before.find((r) => r.id === id)!;
  // The report can be one edit behind the tests while a new run is on its way.
  const current = work.cases.find((c) => c.id === id);
  const bench = { published: live.definition, draft: work.draft, cases: work.cases, runner };

  const open = (which: string) => {
    setPicked(which);
    // On a narrow screen the detail is far below the table, so a press would seem to do nothing.
    requestAnimationFrame(() => {
      const box = detail.current;
      if (box && box.getBoundingClientRect().top > innerHeight / 2) box.scrollIntoView({ behavior: "smooth" });
    });
  };

  useEffect(() => setOptions(undefined), [work.draft, work.cases, live.number]);

  const attempt = async (job: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try { await job(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const publish = () => attempt(async () => {
    const { version } = await api.release({ ...bench, number: next, replaces: live.number, reason: work.reason, kind: "release" });
    save({ ...work, versions: [...work.versions, version], reason: "" });
    published();
  });

  const unchanged = report.changes.length === 0;
  const title = unchanged ? `Draft ${next} is the same as version ${live.number}`
    : report.may_publish ? `Draft ${next} may replace version ${live.number}` : `Do not publish draft ${next}`;
  const edits = report.changes.map((c) => c.path.includes("words") || c.path.endsWith("note") ? c.label : `${c.label}, now “${c.new}”`);
  const story = unchanged ? "Change a setting below and the tests run again."
    : `Changed: ${edits.join("; ")}. The draft fixes ${report.fixed.length} of ${report.count} test requests and breaks ${report.broken.length} that version ${live.number} got right.`;

  const unseen = report.changes.filter((c) => !c.seen_by.length).map((c) => c.label);

  const pick = (path: string) => {
    const value = getAt(work.draft, path), was = getAt(live.definition, path);
    const known = sample.values[path];
    const options = known.some((o) => o.value === value) ? known : [...known, { value, label: String(value) }];
    return (
      <label key={path} className={value !== was ? "changed" : ""}>
        <span>{sample.labels[path]}</span>
        <select value={String(value)} onChange={(e) => setDraft(setAt(work.draft, path, options.find((o) => String(o.value) === e.target.value)!.value))}>
          {options.map((o) => <option key={String(o.value)} value={String(o.value)}>{o.label}</option>)}
        </select>
        {value !== was && <small>Version {live.number}: {known.find((o) => o.value === was)?.label ?? String(was)}</small>}
      </label>
    );
  };
  const write = (path: string, hint: string) => (
    <label key={path} className={getAt(work.draft, path) !== getAt(live.definition, path) ? "changed" : ""}>
      <span>{sample.labels[path]}</span>
      <textarea rows={3} maxLength={600} value={String(getAt(work.draft, path))} onChange={(e) => setDraft(setAt(work.draft, path, e.target.value))} />
      <small>{hint}</small>
    </label>
  );
  const faults = (step: Step) => report.after.filter((r) => r.faults.includes(step)).length;

  const worst = tagOf(rows[0].id, report);
  const why = worst === "Broken" ? `Show why ${rows[0].id} broke` : worst === "Still fails" ? `Show why ${rows[0].id} still fails` : "";

  return (
    <div aria-busy={testing}>
      <p className="intro">For people who build AI agents. Changing one line of a prompt can fix one answer and break three others. This bench
        runs the live version and your draft on the same requests, finds the step at fault, and blocks the release if something that worked is broken.</p>
      <section className={`verdict ${unchanged ? "" : report.may_publish ? "go" : "stop"}`}>
        <div>
          <h1>{title}</h1>
          <p>{story}</p>
          <ul className="gates">
            {report.gates.map((g) => <li key={g.id} className={g.ok ? "ok" : "bad"}><b>{g.ok ? "Pass" : "Stop"}</b> {g.text}</li>)}
            {unseen.length > 0 && <li className="note"><b>Untested</b> No test sees a difference from: {unseen.join(", ")}</li>}
          </ul>
          {why && <button className={report.may_publish ? "" : "main"} onClick={() => open(rows[0].id)}>{why}</button>}
        </div>
        <div className="publish">
          <p className="score"><b>{report.passed}</b> of {report.count} pass <span>version {live.number}: {report.passed_before}</span></p>
          <label><span>Reason for the change log</span>
            <input value={work.reason} maxLength={120} placeholder="What was reported, or why" onChange={(e) => save({ ...work, reason: e.target.value })} /></label>
          <button className="main" disabled={!report.may_publish || testing || busy || !work.reason.trim()} onClick={publish}>Publish draft {next}</button>
          <small>{report.may_publish ? work.reason.trim() ? `Tested by: ${report.evidence}.` : "Write a reason first." : "Opens when no check says Stop."}</small>
        </div>
      </section>
      {error && <p className="error" role="alert">{error}</p>}

      <h2>What draft {next} does, step by step</h2>
      <section className="flow">
        {STEPS.map((step, i) => (
          <article key={step}>
            <h3><i>{i + 1}</i> {STEP_NAMES[step]}</h3>
            <p className="who">{who(step, report.answered_by)}<b className={faults(step) ? "bad" : "ok"}>{faults(step) ? `at fault in ${faults(step)}` : "no faults"}</b></p>
            {Object.keys(sample.values).filter((p) => p.startsWith(step + ".")).map(pick)}
            {step === "read" && <details><summary>Words and extra instruction</summary>
              {(["supplies", "services", "construction"] as Category[]).map((c) => write(`read.words.${c}`, "Separate with commas."))}
              {write("read.note", "Goes to the model only. The rule runner does not read it.")}
            </details>}
            {step === "reply" && <details><summary>Extra instruction</summary>
              {write("reply.note", "Goes to the model only, under Try a request.")}
            </details>}
          </article>
        ))}
      </section>
      <details className="prompt"><summary>Prompts built from these settings</summary>
        <p>Read request</p>
        <pre>{lineDiff(report.prompt_before, report.prompt).map((l, i) => <span key={i} className={l.kind}>{l.kind === "old" ? "- " : l.kind === "new" ? "+ " : "  "}{l.text}{"\n"}</span>)}</pre>
        <p>Write reply</p>
        <pre>{report.reply_prompt}</pre>
      </details>
      <details className="prompt"><summary>Handbook the agent works from</summary>
        <dl>{sample.handbook.map((h) => <div key={h.id}><dt>{h.id} {h.title}<small> from {h.start}{h.end ? ` to ${h.end}` : ""}</small></dt><dd>{h.text}</dd></div>)}</dl>
      </details>

      <div className="split">
        <section>
          <div className="bar">
            <h2>Test requests</h2>
            {sample.model && <span className="runs">
              {report.runner === "model" && <button disabled={testing} onClick={() => test("rules")}>Back to the rule runner</button>}
              <button disabled={testing} onClick={() => test("model")}>{testing ? "Testing…" : "Run tests with the model"}</button></span>}
          </div>
          <p className="source"><b>Answers by: {{ model: "language model", mixed: "language model and rule runner", rules: "rule runner" }[report.answered_by]}</b> {testing ? "Testing…"
            : report.runner === "model" ? report.evidence + "." : sample.model
              ? "Plain code that follows the settings above, not the model." : "No model is connected. Plain code follows the settings above and gives the same answer each time."}</p>
          <div className="scroll">
            <table className="matrix">
              <thead><tr><th>Request</th><th>Version {live.number}</th><th>Draft {next}</th>{STEPS.map((s) => <th key={s}>{STEP_NAMES[s]}</th>)}</tr></thead>
              <tbody>
                {rows.map((r) => {
                  const c = work.cases.find((x) => x.id === r.id), tag = tagOf(r.id, report);
                  return (
                    <tr key={r.id} className={r.id === id ? "on" : ""} onClick={() => open(r.id)}>
                      <th scope="row"><button className="link" aria-pressed={r.id === id}>{r.id}</button> {c?.title}</th>
                      <td>{report.before.find((b) => b.id === r.id)!.passed ? "passes" : "fails"}</td>
                      <td><b className={`tag ${tag.toLowerCase().replace(" ", "-")}`}>{tag}</b></td>
                      {r.steps.map((s) => <td key={s.step}><span className={`cell ${s.status}`}>{CELL[s.status]}</span></td>)}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="key"><span className="cell fault">at fault</span> wrong even when it gets right inputs. <span className="cell carried">carried</span> wrong
            only because an earlier step was. <span className="cell lucky">lucky</span> right here, but wrong on right inputs.</p>
          <button disabled={busy || testing} onClick={() => attempt(async () => setOptions(await api.singleChanges({ ...bench, runner: "rules" })))}>Try every single change</button>
          {options && <>
            <p className="source">Each line is draft {next} with one more setting moved, on all tests, by the rule runner. Word lists and extra instructions are not tried. Best first.</p>
            <div className="scroll"><table className="options">
              <thead><tr><th>Setting</th><th>Moved to</th><th>Pass</th><th>Breaks</th><th>Card by mistake</th><th /></tr></thead>
              <tbody>{options.map((o) => (
                <tr key={o.path + o.value}>
                  <td>{o.label}</td><td>{o.new}</td><td>{o.passed} of {o.count}</td>
                  <td>{o.broken.join(", ") || "none"}</td><td>{o.wrongly_to_card.join(", ") || "none"}</td>
                  <td><button onClick={() => setDraft(setAt(work.draft, o.path, o.value))}>Use this{o.may_publish ? ", opens publishing" : ""}</button></td>
                </tr>))}</tbody>
            </table></div>
          </>}
        </section>
        <div ref={detail} className="detail">{current && <Trace key={`${id}-${JSON.stringify(work.draft)}-${runner}`} sample={sample} definition={work.draft} test={current} row={row}
          before={old} runner={runner} live={live.number} next={next}
          remove={sample.cases.some((c) => c.id === id) ? undefined : () => save({ ...work, cases: work.cases.filter((c) => c.id !== id) })} />}</div>
      </div>
      <p className="follow" role="status"><b>{testing ? "Testing…" : title}</b>{!testing && ` · ${report.passed} of ${report.count} pass`}</p>
    </div>
  );
}
