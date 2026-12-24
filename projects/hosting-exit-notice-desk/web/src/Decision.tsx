import { useState } from "react";
import { addWeeks, answer, applyMove, chance, dateText, money, recordOff, reorder } from "./plan";
import { Timeline } from "./Timeline";
import type { Environment, Plan, Result } from "./types";

interface Props {
  plan: Plan; result: Result; busy: boolean;
  onChange: (label: string, plan: Plan) => Promise<boolean>; onSearch: () => void;
}
const SKILL = { devops: "DevOps", cloud: "Cloud", systems: "Systems" };
const SITE = { us: "US", india: "India" };

export function Decision({ plan, result, busy, onChange, onSearch }: Props) {
  const [open, setOpen] = useState<string>();
  const [all, setAll] = useState(false);
  const useful = result.moves.filter((m) => m.changes_answer || (m.saves ?? 0) > 0);
  const short = useful.length ? useful : result.moves.slice(0, 3);
  const shown = all ? result.moves : short;
  const editing = plan.environments.find((e) => e.name === open);

  return (
    <>
      <section>
        <ul className="reasons">
          {result.blocked.map((b) => <li key={b} className="bad">{b}</li>)}
          {result.reasons.map((r) => <li key={r}>{r}</li>)}
          {result.warnings.map((w) => <li key={w} className="warn">{w}</li>)}
        </ul>
        <div className="scroll">
          <table className="options">
            <thead>
              <tr>
                <th>Answer</th><th>Verdict</th><th className="n">Clients go dark</th><th className="n">Out before it is paid up</th>
                <th className="n">Paid whatever happens</th><th className="n">Holdover, expected</th><th className="n">AWS bill and price of changes</th>
                <th className="n">Expected cost</th><th className="n">Bad case, 1 in 10</th>
              </tr>
            </thead>
            <tbody>
              {result.options.map((o) => (
                <tr key={o.key} className={o.key === result.choice ? "chosen" : o.allowed ? "" : "out"}>
                  <th scope="row">{o.label}<small>{o.why}</small></th>
                  <td data-label="Verdict"><span className={`badge ${o.key === result.choice ? "ok" : o.allowed ? "" : "no"}`}>
                    {o.key === result.choice ? "✓ Best safe answer" : o.allowed ? "Safe, dearer" : "✕ Ruled out"}</span></td>
                  <td className="n" data-label="Clients go dark">{chance(o.dark, plan.dark_tolerance_pct)}</td><td className="n" data-label="Out before it is paid up">{chance(o.in_time)}</td>
                  <td className="n" data-label="Paid whatever happens">{money(o.fixed)}</td><td className="n" data-label="Holdover, expected">{money(o.holdover)}</td>
                  <td className="n" data-label="AWS bill and price of changes">{money(result.aws_bill + result.move_costs)}</td>
                  <td className="n" data-label="Expected cost"><strong>{money(o.expected)}</strong></td><td className="n" data-label="Bad case, 1 in 10">{money(o.bad_case)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="hint foot-note">
          “20 of 100” means 20 of every 100 simulated migrations. Holdover is the higher rate the supplier charges for each month you stay
          after the paid term. Clients go dark when they still run there after the last month the supplier allows.
        </p>
      </section>

      <section id="changes">
        <div className="head">
          <h2>What would change the answer</h2>
          <button className="primary" disabled={busy} onClick={onSearch}>Find a better plan</button>
        </div>
        <p className="hint">Each line is one change to today’s plan, tried on the same {result.runs.toLocaleString("en-US")} simulated migrations. Press Take to make it part of the plan.</p>
        <Taken plan={plan} busy={busy} onChange={onChange} />
        {!useful.length && <p className="hint">No single change lowers the cost or changes the answer. These come closest.</p>}
        <div className="scroll">
          <table className="moves">
            <thead><tr><th>Change</th><th className="n">Price</th><th className="n">Lowers cost by</th><th className="n">Off by term end</th><th>Answer after</th><th /></tr></thead>
            <tbody>
              {shown.map((m) => (
                <tr key={m.kind + m.target}>
                  <th scope="row">{m.label}</th>
                  <td className="n" data-label="Price">{money(m.price)}</td>
                  <td className="n" data-label="Lowers cost by">{m.saves === null ? "no safe answer" : money(m.saves)}</td>
                  <td className="n" data-label="Off by term end">{chance(m.in_time_after)}</td>
                  <td data-label="Answer after">{m.changes_answer ? <span className="badge ok">Changes to: {answer(m.choice_after, plan)}</span> : "Same answer"}</td>
                  <td className="n"><button disabled={busy} aria-label={`Take: ${m.label}`} onClick={() => void onChange(m.label, applyMove(plan, m))}>Take</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {short.length < result.moves.length && (
          <button className="link" onClick={() => setAll(!all)}>
            {all ? "Show fewer changes" : `Show ${result.moves.length - short.length} ${useful.length ? "changes that do not help" : "more changes"}`}
          </button>
        )}
      </section>

      <section>
        <h2>Clients still on the old hosting</h2>
        <p className="hint">In the order your team takes them. A client starts once its people are free, so a later one can start first. Select a client to change it.</p>
        <Timeline plan={plan} result={result} open={open} onOpen={(n) => setOpen(n === open ? undefined : n)} />
        {editing && <Editor key={editing.name + editing.weeks} env={editing} plan={plan} busy={busy} onChange={onChange} onClose={() => setOpen(undefined)} />}
      </section>

      <section>
        <h2>Who is free for client moves this week</h2>
        <div className="scroll">
          <table className="slim">
            <thead><tr><th>Team</th><th className="n">People</th><th className="n">Keeping things running</th><th className="n">Other work</th><th className="n">Free for moves</th></tr></thead>
            <tbody>
              {result.capacity.map((c) => (
                <tr key={c.skill + c.site}>
                  <th scope="row">{c.skill}, {c.site}</th><td className="n">{c.people}</td><td className="n">{c.run}</td><td className="n">{c.work}</td>
                  <td className="n">{c.free < 0 ? <span className="badge no">✕ short by {-c.free}</span> : <strong>{c.free}</strong>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Taken({ plan, busy, onChange }: Pick<Props, "plan" | "busy" | "onChange">) {
  const taken = [
    ...plan.work.filter((w) => w.paused).map((w) => ({
      text: `${w.name} is paused`, undo: "Restart", done: `Restart ${w.name}`,
      next: { ...plan, work: plan.work.map((x) => (x === w ? { ...x, paused: false } : x)) },
    })),
    ...plan.environments.filter((e) => e.freeze_lifted).map((e) => ({
      text: `${e.name} allows a cutover in its freeze`, undo: "Take back", done: `${e.name} keeps its freeze`,
      next: { ...plan, environments: plan.environments.map((x) => (x === e ? { ...x, freeze_lifted: false } : x)) },
    })),
    ...plan.extra.map((x, i) => ({
      text: `One ${SITE[x.site]} ${SKILL[x.skill]} contractor`, undo: "Cancel", done: `No ${SITE[x.site]} ${SKILL[x.skill]} contractor`,
      next: { ...plan, extra: plan.extra.filter((_, j) => j !== i) },
    })),
  ];
  if (!taken.length) return null;
  return (
    <ul className="taken" aria-label="Changes in this plan">
      {taken.map((t, i) => (
        <li key={i}>{t.text} <button disabled={busy} onClick={() => void onChange(t.done, t.next)}>{t.undo}</button></li>
      ))}
    </ul>
  );
}

function Editor({ env, plan, busy, onChange, onClose }: Pick<Props, "plan" | "busy" | "onChange"> & { env: Environment; onClose: () => void }) {
  const [extra, setExtra] = useState("4");
  const [planned, setPlanned] = useState(String(env.weeks));
  const [actual, setActual] = useState(String(env.weeks));
  const at = plan.environments.indexOf(env);
  const good = (text: string) => Number(text) > 0;
  const needs = (["devops", "cloud", "systems"] as const).filter((s) => env[s]).map((s) => `${env[s]} ${SKILL[s]}`).join(", ") || "nobody";
  return (
    <div className="editor">
      <div className="head"><h3>{env.name}</h3><button onClick={onClose}>Close</button></div>
      <p>
        {env.weeks} weeks of work left{env.started ? ", already started" : ""}. Needs {needs}{env.us_only ? ", US staff only" : ""}.
        {" "}The old copy stays {env.bake_weeks} weeks after the cutover.{env.after && ` Can start only after ${env.after}.`}
        {" "}{env.freezes.length ? `No cutover ${env.freezes.map((f) => `${dateText(f.start)} to ${dateText(f.end)}`).join(", or ")}.` : "No freeze."}
      </p>
      <div className="row">
        <label>Weeks of extra work <input type="number" min="0.5" step="0.5" value={extra} onChange={(e) => setExtra(e.target.value)} /></label>
        <button disabled={busy || !good(extra)} onClick={() => void onChange(`${env.name}: rehearsal failed, ${extra} more weeks`, addWeeks(plan, env.name, Number(extra)))}>Rehearsal failed</button>
      </div>
      <div className="row">
        <button disabled={busy || at === 0} onClick={() => void onChange(`${env.name} moves earlier`, reorder(plan, env.name, -1))}>Move earlier</button>
        <button disabled={busy || at === plan.environments.length - 1} onClick={() => void onChange(`${env.name} moves later`, reorder(plan, env.name, 1))}>Move later</button>
      </div>
      <div className="row">
        <label>Weeks planned <input type="number" min="0.5" step="0.5" value={planned} onChange={(e) => setPlanned(e.target.value)} /></label>
        <label>Weeks it took <input type="number" min="0.5" step="0.5" value={actual} onChange={(e) => setActual(e.target.value)} /></label>
        <button disabled={busy || !good(planned) || !good(actual) || plan.environments.length === 1}
          onClick={() => void onChange(`${env.name} is off the old hosting`, recordOff(plan, env.name, Number(planned), Number(actual)))}>
          Record as off the old hosting
        </button>
      </div>
    </div>
  );
}
