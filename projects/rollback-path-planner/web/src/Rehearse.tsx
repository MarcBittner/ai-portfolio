import { useState } from "react";
import { json } from "./api";
import type { Check, Draft, Files, Option, Problem, Rehearsal, Settings, Step } from "./types";
import { fresh, label, minutes, move, safeLine, says, still, who } from "./view";

export interface Choice { id: string; skip: boolean; sql?: string }

interface Props {
  option: Option; rehearsal: Rehearsal | null; plan: Choice[]; checks: Check[]; request: { files: Files; settings: Settings };
  model: boolean; onPlan: (plan: Choice[]) => void; onDownload: () => void;
}

export default function Rehearse({ option, rehearsal, plan, checks, request, model, onPlan, onDownload }: Props) {
  if (!rehearsal) {
    return (
      <section className="steps">
        <h3>{option.title}</h3>
        <p>{option.reason} Change <b>Minutes to a tested hotfix</b> above, and the advice follows whichever safe way is faster.</p>
      </section>
    );
  }
  const bad = rehearsal.broken_steps;
  const at = (id: string) => plan.findIndex((c) => c.id === id);
  const change = (id: string, more: Partial<Choice>) => onPlan(plan.map((c) => (c.id === id ? { ...c, ...more } : c)));
  return (
    <section className="steps">
      <div className="title">
        <div>
          <h3>Rehearsal: {option.title}</h3>
          <p className={rehearsal.safe ? "good" : "bad"}>
            {rehearsal.safe
              ? safeLine(rehearsal)
              : bad ? `${bad} of ${rehearsal.steps.length} steps break something.` : rehearsal.left.join(". ")}
          </p>
        </div>
        {rehearsal.safe && <button className="main" onClick={onDownload}>Download runbook</button>}
      </div>
      <p className="hint">Untick a step or move it, and the rehearsal runs again.</p>
      <ol>
        {rehearsal.steps.map((s) => (
          <StepRow key={s.id} step={s} checks={s.kind === "ddl" ? checks : []} request={request}
            canDraft={option.key === "repair"} model={model} on={!plan[at(s.id)]?.skip} first={at(s.id) === 0} last={at(s.id) === plan.length - 1}
            onSkip={(skip) => change(s.id, { skip })} onMove={(by) => onPlan(move(plan, at(s.id), by))}
            onSql={(sql) => change(s.id, { sql, skip: false })} />
        ))}
      </ol>
    </section>
  );
}

interface RowProps {
  step: Step; checks: Check[]; canDraft: boolean; model: boolean; on: boolean; first: boolean; last: boolean; request: Props["request"];
  onSkip: (skip: boolean) => void; onMove: (by: number) => void; onSql: (sql: string) => void;
}

function StepRow({ step: s, checks, canDraft, model, on, first, last, request, onSkip, onMove, onSql }: RowProps) {
  const old = still(s);
  return (
    <li className={`step ${s.status}`}>
      <div className="head">
        <input type="checkbox" checked={on} aria-label={`Include: ${s.title}`} onChange={(e) => onSkip(!e.target.checked)} />
        <b>{s.title}</b>
        <span className={`mark ${s.status}`}>{label(s)}</span>
        <span className="time">{s.skip ? "" : `at ${minutes(s.at)}`}</span>
        <span className="arrows">
          <button aria-label={`Move up: ${s.title}`} disabled={first} onClick={() => onMove(-1)}>↑</button>
          <button aria-label={`Move down: ${s.title}`} disabled={last} onClick={() => onMove(1)}>↓</button>
        </span>
      </div>
      {fresh(s).length > 0 && <Problems list={fresh(s)} />}
      {old.length > 0 && (
        <details><summary>{old.length} failure{old.length > 1 ? "s" : ""} from the steps before still there</summary><Problems list={old} /></details>
      )}
      {s.sql !== undefined
        ? <Sql sql={s.sql} checks={checks} canDraft={canDraft} model={model} request={request} onSql={onSql} why={s.why} />
        : (
          <details><summary>Command and reason</summary><p>{s.why}</p><pre>{s.command}</pre></details>
        )}
    </li>
  );
}

function Problems({ list }: { list: Problem[] }) {
  return (
    <div className="scroll">
      <table>
        <tbody>
          {list.map((p, i) => (
            <tr key={i} className={p.level}>
              <td className="who">{who(p)}</td>
              <td>
                {says(p)}
                {p.sql && <details><summary>Statement</summary><pre>{p.sql}</pre></details>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Sql({ sql, checks, canDraft, model, request, onSql, why }: {
  sql: string; checks: Check[]; canDraft: boolean; model: boolean; request: Props["request"]; onSql: (sql: string) => void; why: string;
}) {
  const [value, setValue] = useState(sql);
  const [first] = useState(sql);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const ask = async () => {
    setBusy(true);
    setError("");
    try {
      const d = await json<Draft>("/api/draft-repair", request);
      setDraft(d);
      setValue(d.sql);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const list = draft && value === draft.sql ? draft.checks : value === sql ? checks : [];
  return (
    <div className="sql">
      <p>{why}</p>
      <textarea aria-label="SQL of this step" spellCheck={false} value={value} rows={Math.min(14, value.split("\n").length + 1)}
        onChange={(e) => setValue(e.target.value)} />
      <div className="row">
        <button onClick={() => onSql(value)}>Rehearse this SQL</button>
        {canDraft && <button onClick={() => void ask()} disabled={busy}>{busy ? "Drafting…" : "Draft repair with AI"}</button>}
      </div>
      {value !== sql && <p className="unsaved">Not rehearsed yet. The rehearsal and the runbook still use the SQL from before.</p>}
      {error && <p className="error">{error}</p>}
      {canDraft && !draft && (
        <p className="source">{value === first ? "Written by the planner's rules, no model." : "Edited by hand."}
          {!model && " No model is connected here, so the button asks the same rules."}</p>
      )}
      {draft && value !== draft.sql && <p className="source">Edited by hand after the draft.</p>}
      {draft && value === draft.sql && (
        <p className="source"><b>Written by: {draft.label}.</b> {draft.note}
          {draft.rejected && <details><summary>Rejected SQL</summary><pre>{draft.rejected}</pre></details>}
        </p>
      )}
      {list.length > 0 && (
        <ul className="checks">
          {list.map((c) => <li key={c.text} className={c.ok ? "ok" : "no"}><b>{c.ok ? "Pass" : "Fail"}</b> {c.text}{c.detail && `: ${c.detail}`}</li>)}
        </ul>
      )}
    </div>
  );
}
