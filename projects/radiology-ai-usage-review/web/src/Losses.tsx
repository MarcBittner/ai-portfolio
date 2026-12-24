import { useState } from "react";
import type { Account } from "./App";
import { type Analysis, inSegment, outcome } from "./core/analyse";
import { longDate, stamp } from "./core/dates";
import type { Agreed, FixCheck, Plan } from "./core/plan";
import { type Cause, STEPS, type Step, type Study } from "./core/types";
import { NumberField } from "./fields";
import { onsetText, pct, segmentText, STEP_TEXT } from "./view";

interface Props {
  account: Account;
  a: Analysis;
  plan: Plan;
  checks: FixCheck[];
  pending: Agreed[];
  change: (patch: Partial<Account>) => void;
}

const CHECK_TEXT = { worked: "Worked", part: "Half done", not_working: "Not working", too_early: "Too early to say" };

export function Losses({ account, a, plan, checks, pending, change }: Props) {
  const [open, setOpen] = useState<Step | null>(null);
  let left = a.eligible;
  return (
    <>
      {(checks.length > 0 || pending.length > 0) && (
        <div className="checks">
          <h2>Did the agreed fixes work?</h2>
          <ul>
            {checks.map((c) => (
              <li key={c.fix.id} className={c.verdict}>
                <b>{CHECK_TEXT[c.verdict]}</b> {c.fix.title}. Loss was {pct(c.fix.lossNow)}, now {c.studies ? pct(c.lossAfterFix) : "unknown"} in {c.studies} studies.
                {c.missed && ` What is left: ${segmentText(c.missed)}. Go back and show them the study numbers below.`}
              </li>
            ))}
            {pending.map((p) => <li key={p.fix.id}><b>Agreed</b> {p.fix.title}. Lands {longDate(p.lands)}.</li>)}
          </ul>
        </div>
      )}
      <h2>Every eligible X-ray has to pass four steps</h2>
      <p className="lead">Each lost study is counted once, at the first step it fails. Press a step to see the evidence.</p>
      <ol className="ladder">
        {STEPS.map((step) => {
          const before = left, lost = a.lost[step];
          left -= lost;
          return (
            <li key={step}>
              <button className="rung" aria-expanded={open === step} onClick={() => setOpen(open === step ? null : step)}>
                <span className="name">{STEP_TEXT[step].title}</span>
                <span className="bar" aria-hidden="true">
                  <i className="kept" style={{ width: `${(left / Math.max(1, a.eligible)) * 100}%` }} />
                  <i className="gone" style={{ width: `${((before - left) / Math.max(1, a.eligible)) * 100}%` }} />
                </span>
                <span className="count"><b>{lost}</b> {STEP_TEXT[step].lost}</span>
                <span className="cue">{open === step ? "Close" : "Evidence"}</span>
              </button>
              {open === step && <Evidence step={step} a={a} plan={plan} />}
            </li>
          );
        })}
        <li className="end"><b>{a.used}</b> of {a.eligible} used: {pct(a.usedShare)}</li>
      </ol>
      <Scope account={account} a={a} change={change} />
    </>
  );
}

function Evidence({ step, a, plan }: { step: Step; a: Analysis; plan: Plan }) {
  const causes = a.causes.filter((c) => c.step === step);
  const lost = a.studies.filter((s) => outcome(s) === step);
  if (!lost.length) return <div className="evidence"><p>Nothing is lost at this step.</p></div>;
  return (
    <div className="evidence">
      {causes.map((c) => <CauseBlock key={c.segment.dimension + c.segment.value} c={c} />)}
      {(step === "not_sent" || step === "no_result") && a.unexplained[step] > 0 && (
        <p>{causes.length ? `The other ${a.unexplained[step]} are spread out.` : `These ${a.unexplained[step]} are spread out: no device, name, source or time of day stands out.`}{" "}
          {a.unexplained[step] >= 20 ? "Do not guess a cause. Go through ten of them with the PACS team." : ""}</p>
      )}
      {step === "late" && <p>{a.late.slowAi} would have been in time at the promised speed, so the delay is ours to fix. {a.late.fastReader} were
        signed before even the promised time had passed, so nobody should chase those.</p>}
      {step === "not_opened" && (
        <>
          {plan.options.filter((o) => o.fix.step === "not_opened").map((o) => <p key={o.fix.id}><b>{o.fix.title}.</b> {o.fix.why}.</p>)}
          <div className="scroll"><table>
            <thead><tr><th>Reader code</th><th>Results ready in time</th><th>Opened</th><th>Share</th></tr></thead>
            <tbody>{a.readers.map((r) => <tr key={r.reader}><td>{r.reader}</td><td>{r.total}</td><td>{r.opened}</td><td>{pct(r.opened / r.total)}{r.total < 20 ? " (too few to judge)" : ""}</td></tr>)}</tbody>
          </table></div>
          <p className="hint">Use this to find missing access and screens. It is not a measure of anyone's work.</p>
        </>
      )}
      <Examples step={step} list={causes.length ? lost.filter((s) => causes.some((c) => inSegment(s, c.segment))) : lost} />
    </div>
  );
}

function CauseBlock({ c }: { c: Cause }) {
  const row = (name: string, lost: number, total: number) => <tr><td>{name}</td><td>{lost} of {total}</td><td>{total ? pct(lost / total) : "no studies"}</td></tr>;
  return (
    <>
      <p><b>{c.lost} {segmentText(c.segment)}.</b> {onsetText(c)}{c.reason && ` Status given: ${c.reason}.`}</p>
      <div className="scroll"><table>
        <thead><tr><th>Group</th><th>Lost here</th><th>Share</th></tr></thead>
        <tbody>{row(segmentText(c.segment), c.lost, c.total)}{row("All other studies", c.restLost, c.restTotal)}</tbody>
      </table></div>
      {c.sameAs.length > 0 && <p className="warn">The same studies are also {c.sameAs.map(segmentText).join(" and ")}. This log cannot tell which one is to blame, so ask before you name it.</p>}
    </>
  );
}

function Examples({ step, list }: { step: Step; list: Study[] }) {
  const [done, setDone] = useState("");
  const ids = list.map((s) => s.id).join("\n");
  const copy = async () => {
    try { await navigator.clipboard.writeText(ids); setDone(`${list.length} study numbers copied.`); }
    catch { setDone("The browser refused to copy. Use the download."); }
  };
  return (
    <>
      <h3>Show them these</h3>
      <div className="scroll"><table>
        <thead><tr><th>Study</th><th>Acquired</th><th>Device</th><th>Description</th><th>Reader</th></tr></thead>
        <tbody>{list.slice(-5).reverse().map((s) => <tr key={s.id}><td>{s.id}</td><td>{stamp(s.acquired)}</td><td>{s.device}</td><td>{s.description}</td><td>{s.reader}</td></tr>)}</tbody>
      </table></div>
      <div className="row">
        <button className="quiet" onClick={copy}>Copy all {list.length} study numbers</button>
        <a className="quiet" download={`${step}.txt`} href={`data:text/plain;charset=utf-8,${encodeURIComponent(ids)}`}>Download the list</a>
        <span role="status" className="hint">{done}</span>
      </div>
    </>
  );
}

function Scope({ account, a, change }: Pick<Props, "account" | "a" | "change">) {
  const s = account.settings, set = (patch: object) => change({ settings: { ...s, ...patch } });
  return (
    <details className="scope">
      <summary>What counts as eligible</summary>
      <p>Left out of the {a.eligible}: {a.leftOut.child} under {s.minAge}, {a.leftOut.notInScope} by description, {a.leftOut.unreported} not reported yet. Match these words to the contract.</p>
      <div className="row">
        <label className="field"><span>Description contains</span><input maxLength={200} value={s.include} onChange={(e) => set({ include: e.target.value })} /></label>
        <label className="field"><span>But not</span><input maxLength={200} value={s.exclude} onChange={(e) => set({ exclude: e.target.value })} /></label>
        <NumberField label="Youngest age" value={s.minAge} min={0} max={99} onChange={(minAge) => set({ minAge })} />
      </div>
    </details>
  );
}
