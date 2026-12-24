import { useState } from "react";
import { call } from "./api";
import type { Check, Finding, Fix, Review, Ruling } from "./types";
import { money, type Work } from "./view";

type Props = {
  work: Work; review: Review; onPick: (id: string) => void;
  onRule: (ids: string[], r: Ruling) => void; onApply: (checks: Check[]) => void;
};

export function Findings({ work, review, onPick, onRule, onApply }: Props) {
  const n = review.findings.length;
  const reward = (id: string) => money(review.cases.find((c) => c.id === id)?.reward ?? 0);
  return (
    <section>
      <h2>{n ? `What blocks this task (${n})` : "Nothing blocks this task"}</h2>
      {!n && <p className="lead">The reference solution earns {reward("probe:reference")}, doing nothing earns {reward("probe:idle")}, every probe and every
        counted run is scored right.</p>}
      <ol className="findings">
        {review.findings.map((f) => (
          <Item key={`${f.id}-${work.past.length}`} f={f} work={work} review={review} onPick={onPick} onRule={onRule} onApply={onApply} />
        ))}
      </ol>
    </section>
  );
}

function Item({ f, work, review, onPick, onRule, onApply }: Props & { f: Finding }) {
  const [fix, setFix] = useState<Fix | null>(null);
  const [state, setState] = useState<"" | "busy" | string>("");
  const label = (id: string) => review.cases.find((c) => c.id === id)?.label ?? id;

  async function suggest() {
    setState("busy");
    try {
      setFix(await call<Fix>("/api/fix", { spec: work.spec, rulings: work.rulings, recorded: work.recorded, finding: f.id }));
      setState("");
    } catch (e) {
      setState((e as Error).message);
    }
  }

  return (
    <li>
      <div className="row">
        <div className="text">
          <h3>{f.title}</h3>
          <p>{f.detail}</p>
          {f.cases.length > 0 && <p className="chips">{f.cases.slice(0, 8).map((id) => (
            <button key={id} className="chip" onClick={() => onPick(id)}>{label(id)}</button>
          ))}</p>}
        </div>
        <div className="acts">
          {f.kind === "ruling" && <>
            <button className="main" onClick={() => onRule(f.cases, "pass")}>Yes, should be paid</button>
            <button onClick={() => onRule(f.cases, "fail")}>No, should be refused</button>
          </>}
          {f.fixable && !fix && <button className="main" disabled={state === "busy"} onClick={suggest}>
            {state === "busy" ? "Trying changes…" : "Suggest a fix"}</button>}
        </div>
      </div>
      {state && state !== "busy" && <p className="error" role="alert">{state}</p>}
      {fix && <Proposal fix={fix} onApply={onApply} onClose={() => setFix(null)} />}
    </li>
  );
}

function Proposal({ fix, onApply, onClose }: { fix: Fix; onApply: (c: Check[]) => void; onClose: () => void }) {
  const flips = fix.flips.slice(0, 6);
  return (
    <div className="proposal">
      <p><b>{fix.what ?? "No fix found"}.</b> {fix.why}</p>
      {fix.tried.length > 0 && <ul className="tried">{fix.tried.map((t) => (
        <li key={t.what + t.because}><b>{t.what}</b> was tried and refused: {t.because}.</li>
      ))}</ul>}
      {fix.edits.map((e) => (
        <div key={e.id} className="diff scroll">
          {e.before && <pre className="minus">- {describe(e.before)}</pre>}
          {e.after && <pre className="plus">+ {describe(e.after)}</pre>}
        </div>
      ))}
      {flips.length > 0 && <p>Rewards that change: {flips.map((x) => `${x.label} ${money(x.before)} to ${money(x.after)}`).join(", ")}
        {fix.flips.length > flips.length && `, and ${fix.flips.length - flips.length} more`}.</p>}
      <p className="muted"><b>{fix.source}.</b> {fix.model_note}</p>
      <p className="acts">
        {fix.checks && <button className="main" onClick={() => onApply(fix.checks!)}>Apply fix</button>}
        <button onClick={onClose}>Close</button>
      </p>
    </div>
  );
}

const describe = (c: Check) => `${c.id} (${c.kind === "goal" ? `goal, weight ${c.weight}` : "guard"})\n  ${c.sql}`;
