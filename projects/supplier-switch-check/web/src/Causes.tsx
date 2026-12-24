import type { About, CauseLine, LenderRule, Rules, Run } from "./api";
import { RULES, typed } from "./format";

interface Props {
  about: About; run: Run; rules: Rules; onRules: (r: Rules) => void; lender: LenderRule; onLender: (l: LenderRule) => void; busy: boolean; compare: () => void;
}

export function Causes({ about, run, rules, onRules, lender, onLender, busy, compare }: Props) {
  const suppliers = run.options.kind === "suppliers";
  const found = run.summary?.causes ?? [];
  // A rule that did its work leaves no people behind, but its switch has to stay on the table.
  const settled = suppliers ? Object.entries(about.causes).filter(([id, c]) => c.rule && !found.some((f) => f.id === id))
    .map(([id, c]): CauseLine => ({ id, text: c.text, moved: 0, answers: 0, action: { kind: "nothing" } })) : [];
  return (
    <>
      <div className="scroll">
        <table className="stack">
          <thead><tr><th>Cause</th><th className="n">People whose numbers move</th><th className="n">Answers or reasons that change</th><th>What to do</th></tr></thead>
          <tbody>
            {[...found, ...settled].map((c) => {
              const rule = suppliers && RULES.find((r) => r.id === about.causes[c.id]?.rule);
              return (
                <tr key={c.id}>
                  <td>{c.text}</td><td className="n" data-label="People whose numbers move">{run.summary ? c.moved : ""}</td>
                  <td className="n" data-label="Answers or reasons that change">{run.summary ? c.answers : ""}</td>
                  <td>
                    {rule ? <label className="switch"><input type="checkbox" role="switch" checked={rules[rule.id]} disabled={busy}
                      onChange={(e) => onRules({ ...rules, [rule.id]: e.target.checked })} /> {rule.name}</label> : null}
                    {rule && c.action.kind === "keep" ? <br /> : null}
                    {c.action.kind === "keep" ? (suppliers ? "Keep these people on the current supplier" : "Look at these people before the release") : null}
                    {!rule && c.action.kind === "nothing" ? "Nothing, no answer changes" : null}
                  </td>
                </tr>
              );
            })}
            {run.summary && !found.length && !settled.length && <tr><td colSpan={4}>No number moved.</td></tr>}
          </tbody>
        </table>
      </div>
      <form className="row" onSubmit={(e) => { e.preventDefault(); compare(); }}>
        <label>Lowest average monthly income <input inputMode="decimal" size={8} value={lender.min_income} pattern="[0-9]{1,7}([.][0-9]{1,2})?" required disabled={busy}
          onChange={(e) => onLender({ ...lender, min_income: e.target.value })} /></label>
        <label>Most days below zero <input type="number" min={0} max={90} value={typed(lender.max_days_below_zero)} required disabled={busy}
          onChange={(e) => onLender({ ...lender, max_days_below_zero: e.target.valueAsNumber })} /></label>
        <button disabled={busy}>Compare again</button>
      </form>
    </>
  );
}
