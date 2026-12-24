import { useEffect, useMemo, useState } from "react";
import { stringify } from "yaml";
import { parsePatches, type Proposal } from "./engine/input";
import { evaluate, fixFor, type Evaluation, type Prepared } from "./engine/plan";
import { messageOf, usd } from "./engine/quantity";

const moves = (saving: number) => (saving > 0.5 ? `drops by ${usd(saving)}` : saving < -0.5 ? `rises by ${usd(-saving)}` : "does not move");
const text = (p: Proposal) => stringify(p.patches, { lineWidth: 100 });

export function Detail({ p, change, alone, error, repaired, onChange }: {
  p: Prepared; change: Proposal; alone: Evaluation | null; error: string | null; repaired: string | undefined;
  onChange: (c: Proposal, note?: string) => void;
}) {
  const [draft, setDraft] = useState(text(change));
  const [problem, setProblem] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);
  useEffect(() => { setDraft(text(change)); setProblem(null); }, [change]);
  useEffect(() => setChecked(false), [change.id]);
  const fix = useMemo(() => (alone && alone.verdict !== "ship" ? fixFor(p, change) : null), [p, change, alone]);

  const checkPatch = () => {
    try {
      const next = { ...change, patches: parsePatches(draft) };
      evaluate(p, [next]);
      onChange(next);
      setChecked(true);
    } catch (e) {
      setChecked(false);
      setProblem(messageOf(e));
    }
  };

  return (
    <section className="card detail" id="detail">
      <h2>{change.title}</h2>
      {error && <p className="problem" role="alert">{error}</p>}
      {alone && (
        <>
          <p>Checked alone: the cost tool says <b>{usd(change.claimed)}</b> a month, the bill <b>{moves(alone.saving)}</b>. {alone.why}</p>
          {alone.findings.length > 0 && <ul className="findings">{alone.findings.map((f) => <li key={f.code + f.workload} className={f.level}><b>{f.level === "hold" ? "✕ Hold" : "! Note"}</b> {f.text}</li>)}</ul>}
        </>
      )}
      {repaired && <p className="repaired">{alone?.verdict === "ship" ? <b className="good">✓ Repaired.</b> : <b>{alone?.verdict === "hold" ? "Changed, but still on hold." : "Safe now, but it saves nothing alone."}</b>} {repaired} Press Find the best safe set again to see where it fits.</p>}
      {fix && (
        <div className="fix">
          <p><b>Suggested repair.</b> {fix.note}</p>
          <button className="primary" onClick={() => onChange(fix.proposal, fix.note)}>Apply suggested repair</button>
        </div>
      )}
      <label htmlFor="patch">Patch (edit it and check again)</label>
      <textarea id="patch" spellCheck={false} rows={Math.min(22, draft.split("\n").length + 1)} value={draft} onChange={(e) => setDraft(e.target.value)} />
      {problem && <p className="problem" role="alert">{problem}</p>}
      {checked && !problem && alone && <p className="repaired" role="status">Checked. The bill {moves(alone.saving)}. {alone.verdict === "hold" ? "It is on hold, for the reason above." : "It breaks no rule alone."}</p>}
      <div className="row">
        <button onClick={checkPatch}>Check this patch</button>
        <button onClick={() => window.scrollTo(0, 0)}>Back to the decision</button>
      </div>
    </section>
  );
}
