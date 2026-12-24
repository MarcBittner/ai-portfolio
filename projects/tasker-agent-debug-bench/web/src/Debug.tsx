import { useEffect, useState } from "react";
import * as api from "./api";
import type { Build, Case, Repair, RunResult, Sample, StepId, Verdict } from "./types";
import { STEP_IDS, answerText, diagnosis, marks } from "./view";

const VERDICT: Record<Verdict, string> = { ok: "Right", fed: "Got wrong input", broken: "Broke here", luck: "Right by luck" };

interface Props {
  memo: Case; result: RunResult; bench: api.Bench; sample: Sample; hasDraft: boolean;
  onTry: (b: Build) => void; onOpen: (id: string) => void; onRemove?: () => void;
}

export default function Debug({ memo, result, bench, sample, hasDraft, onTry, onOpen, onRemove }: Props) {
  const [which, setWhich] = useState<"base" | "draft">("draft");
  const [found, setFound] = useState<Repair[] | null>(null);
  const [asked, setAsked] = useState(bench.reader === "rules");
  const [error, setError] = useState("");
  const names = Object.fromEntries(sample.steps.map((s) => [s.id, s.name])) as Record<StepId, string>;
  const r = result[hasDraft ? which : "draft"][memo.id];
  const faulty = result.base[memo.id].faults.length + result.draft[memo.id].faults.length > 0;
  const { base, draft, cases, reader } = bench;

  useEffect(() => setAsked(reader === "rules"), [reader]);
  useEffect(() => {
    if (!asked || !faulty) return;
    let live = true;
    setError("");
    setFound(null);
    api.repairs({ base, draft, cases, reader }, memo.id)
      .then((x) => live && setFound(x.repairs), (e) => live && setError(e.message));
    return () => { live = false; };
  }, [asked, faulty, base, draft, cases, reader, memo.id]);

  const why = result.reads?.why[memo.id];
  return <div className="debug">
    <div className="head">
      <h2>{memo.id} {memo.title}</h2>
      {hasDraft && <div className="switch">
        <button aria-pressed={which === "base"} onClick={() => setWhich("base")}>Build {base.version}</button>
        <button aria-pressed={which === "draft"} onClick={() => setWhich("draft")}>Draft</button>
      </div>}
      {onRemove && <button onClick={onRemove}>Remove this memo</button>}
    </div>
    <p className={`diagnosis ${r.status}`}>{diagnosis(r, names)}</p>
    {why && (which === "draft" || !hasDraft) && <p className="hint">Step 1 here is the rule-based reader: {why}.</p>}

    <div className="scroll">
      <table className="chain">
        <thead><tr><th>Step</th><th>Said in this run</th><th>Said when given the right input</th><th>Right answer</th></tr></thead>
        <tbody>
          {STEP_IDS.map((id, i) => {
            const s = r.steps[id];
            const rightLines = answerText(id, s.right, sample.reasons);
            const cell = (a: typeof s.said) => answerText(id, a, sample.reasons)
              .map((t) => <div key={t} className={rightLines.includes(t) ? "" : "badtext"}>{t}</div>);
            return <tr key={id} className={s.verdict}>
              <th scope="row">{i + 1}. {names[id]}<span className={`tag ${s.verdict}`}>{VERDICT[s.verdict]}</span></th>
              <td>{cell(s.said)}</td><td>{cell(s.given_right_input)}</td><td>{cell(s.right)}</td>
            </tr>;
          })}
        </tbody>
      </table>
    </div>

    <div className="two">
      <div>
        <h3>Repairs that make the faulty step right</h3>
        {!faulty && <p className="hint">Nothing to repair in this memo.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        {faulty && !asked && <button onClick={() => setAsked(true)}>Find repairs with the live model</button>}
        {faulty && asked && !found && !error && <p className="hint">Trying every single change on all memos</p>}
        {found?.length === 0 && <p className="hint">No single change repairs a step here. Use Agent settings to combine changes.</p>}
        {found?.map((f) => <div className="repair" key={f.key + f.value}>
          <p className="where">Step {STEP_IDS.indexOf(f.step) + 1}, {names[f.step]}</p>
          <p><b>{f.label}</b></p>
          <p className="effect">{f.counts.fixed} repaired, <span className={f.counts.caused ? "badtext" : ""}>{f.counts.caused} broken</span>
            {f.counts.uncovered > 0 && <>, {f.counts.uncovered} hidden {f.counts.uncovered === 1 ? "fault" : "faults"} shown</>}</p>
          {f.hurts.length > 0 && <p className="effect">See {f.hurts.map((id) =>
            <button className="link" key={id} onClick={() => onOpen(id)}>{id}</button>)}</p>}
          <button disabled={f.in_draft} onClick={() => { setWhich("draft"); onTry(f.build); }}>{f.in_draft ? "In the draft" : "Try this repair"}</button>
        </div>)}
      </div>
      <div>
        <h3>The memo</h3>
        <pre className="paper">{marks(memo.memo, r.steps.read.said.suspense, memo.expected.read.suspense)
          .map((p, i) => (p.mark ? <mark key={i} className={p.mark}>{p.text}</mark> : p.text))}</pre>
        <p className="hint"><mark className="right">Right suspense</mark> <mark className="said">What step 1 took instead</mark></p>
      </div>
    </div>
  </div>;
}
