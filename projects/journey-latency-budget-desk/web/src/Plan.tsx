import { useState } from "react";
import type { Analysis, Change, Named, Search } from "./types";
import { keyOf, same } from "./view";

const VERDICTS = {
  go: "Go. Every promise holds on the recorded requests.",
  no: "No go. This plan does not keep every promise.",
  refused: "Refused. This plan may not go ahead, whatever it does for speed.",
};

function Verdict({ a }: { a: Analysis }) {
  if (!a.changes.length) return null;
  const text = VERDICTS[a.verdict];
  const result = a.journeys.map((j, i) => `${j.name}: late requests ${a.today[i].late} → ${j.late} of ${j.n}, ending with a person ${a.today[i].handover_pct.toFixed(1)}% → ${j.handover_pct.toFixed(1)}%.${j.why.length ? ` Not good enough: ${j.why.join("; ")}.` : ""}`);
  return (
    <div id="verdict" className={`verdict ${a.verdict}`} role="status">
      <strong>{a.verdict === "go" ? "✓" : "✕"} {text}</strong>
      <ul>{[...a.refusals, ...result].map((w) => <li key={w}>{w}</li>)}</ul>
      {a.idle.map((c) => <p key={c}>No effect on any recorded request: {c}.</p>)}
    </div>
  );
}

type Props = {
  a: Analysis; plan: Change[]; found: Search | null; busy: boolean;
  onToggle: (c: Change) => void; onSearch: () => void; onUse: (c: Change[]) => void; onClear: () => void; onAdd: (c: Change) => void;
};

function AddOwn({ a, onAdd }: { a: Analysis; onAdd: (c: Change) => void }) {
  const steps = a.steps.map((s) => s.step);
  const [kind, setKind] = useState<Change["kind"]>("timeout");
  const [step, setStep] = useState("");
  const [value, setValue] = useState("3");
  const [journey, setJourney] = useState("");
  const chosen = steps.includes(step) ? step : steps[0];
  const n = Number(value.trim().replace(",", "."));
  const ready = kind === "early" || (kind === "model" ? value.trim() !== "" : n > 0 && (kind !== "attempts" || Number.isInteger(n)));
  const add = () => onAdd(
    kind === "timeout" ? { kind, step: chosen, ms: Math.max(1, Math.round(n * 1000)), journey: journey || null }
      : kind === "attempts" ? { kind, step: chosen, max: n }
        : kind === "model" ? { kind, step: chosen, model: value.trim() } : { kind, step: chosen });
  return (
    <details>
      <summary>Add a change of your own</summary>
      <form className="controls" onSubmit={(e) => { e.preventDefault(); if (ready) add(); }}>
        <label>Change
          <select value={kind} onChange={(e) => { const k = e.target.value as Change["kind"]; setKind(k); setValue(k === "timeout" ? "3" : k === "attempts" ? "1" : ""); }}>
            <option value="timeout">Give up after</option>
            <option value="attempts">Limit attempts</option>
            <option value="early">Start early</option>
            <option value="model">Use another model</option>
          </select>
        </label>
        <label>Step
          <select value={chosen} onChange={(e) => setStep(e.target.value)}>{steps.map((s) => <option key={s}>{s}</option>)}</select>
        </label>
        {kind !== "early" && (
          <label>{kind === "timeout" ? "Seconds" : kind === "attempts" ? "Attempts" : "Model name"}
            <input value={value} onChange={(e) => setValue(e.target.value)} size={10} inputMode={kind === "model" ? "text" : "decimal"} />
          </label>
        )}
        {kind === "timeout" && (
          <label>For
            <select value={journey} onChange={(e) => setJourney(e.target.value)}>
              <option value="">every journey</option>
              {a.today.map((j) => <option key={j.name}>{j.name}</option>)}
            </select>
          </label>
        )}
        <button disabled={!ready}>Add to plan</button>
      </form>
    </details>
  );
}

export function Plan({ a, plan, found, busy, onToggle, onSearch, onUse, onClear, onAdd }: Props) {
  const own = a.changes.filter((c) => !a.choices.some((o) => same(o, c)));
  const rows: Named[] = [...a.choices, ...own];
  const best = found?.best[0];
  const ticked = best && best.changes.length === plan.length && best.changes.every((c) => plan.some((p) => same(p, c)));
  return (
    <section id="plan">
      <h2>What would you ask the teams to change?</h2>
      <p>Tick a change to replay every recorded request with it. Or let the desk look for the plan that asks the fewest teams to move.</p>
      <div className="controls">
        <button className="primary" onClick={onSearch} disabled={busy}>Find the smallest plan</button>
        <button onClick={onClear} disabled={!plan.length}>Clear the plan</button>
      </div>
      {found && (
        <div className="found" role="status">
          {found.already ? <p>Every promise already holds. No team has to change anything.</p>
            : best ? (
              <p>Tested {found.tested} plans, {found.holding} hold. The smallest asks {best.teams.length}{" "}
                {best.teams.length === 1 ? "team" : "teams"} to move ({best.teams.join(" and ")}){ticked ? " and is ticked below" : ""}.</p>
            ) : (
              <>
                <p>Tested {found.tested} plans of up to three changes. None holds.
                  {found.closest ? " The closest one still fails:" : " There is nothing here to change: add a change of your own or revisit the promise."}</p>
                {found.closest && <ul>{found.closest.why.map((w) => <li key={w}>{w}</li>)}</ul>}
                {found.closest && <button onClick={() => onUse(found.closest!.changes)}>Load the closest plan</button>}
              </>
            )}
          {found.cut_short && <p>The search stopped at its limit after {found.tested} plans.</p>}
        </div>
      )}
      <Verdict a={a} />
      {!rows.length && <p className="quiet">The recording suggests no change by itself. Add one of your own.</p>}
      <ul className="choices">
        {rows.map((c) => {
          const on = plan.some((p) => same(p, c));
          const alone = found?.alone.find((x) => same(x, c));
          return (
            <li key={keyOf(c) + c.label} className={on ? "on" : ""}>
              <label>
                <input type="checkbox" checked={on} onChange={() => onToggle(c)} />
                <span><strong>{c.label}</strong><small>Asked of {c.team}</small>
                  {alone && <small className={alone.ok ? "good" : "bad"}>
                    {alone.refused ? "Refused: " : alone.ok ? "Enough alone" : "Not enough alone: "}{alone.why.join("; ")}
                  </small>}
                </span>
              </label>
            </li>
          );
        })}
      </ul>
      <AddOwn a={a} onAdd={onAdd} />
      {a.changes.length > 0 && <p className={`foot ${a.verdict}`}><strong>{a.verdict === "go" ? "✓" : "✕"} {VERDICTS[a.verdict]}</strong> <a href="#verdict">See why</a></p>}
    </section>
  );
}
