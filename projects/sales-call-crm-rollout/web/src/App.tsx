import { useEffect, useRef, useState } from "react";
import { get, post } from "./api";
import { AddRun, type Run } from "./AddRun";
import { Evidence } from "./Evidence";
import { Matrix } from "./Matrix";
import { TryCall } from "./TryCall";
import type { Mode, Plan, Sample } from "./types";
import { changes, hours, list, money, unseen } from "./words";

type State = { settings: Record<string, string>; limits: Record<string, string>; pins: Record<string, string>; run: Run | null };
const KEY = "sales-call-crm-rollout";
const MAIN = [["reps", "Reps who use it"], ["calls_per_day", "Calls per rep a day"], ["budget", "Model budget a month, $"]];
const MORE = [
  ["work_days", "Working days a month"], ["call_tokens", "Tokens in one full call"], ["prompt_tokens", "Tokens of instructions"],
  ["answer_tokens", "Tokens per answer"], ["small_in", "Small model, $ per million in"], ["small_out", "Small model, $ per million out"],
  ["large_in", "Large model, $ per million in"], ["large_out", "Large model, $ per million out"], ["rep_hourly", "Cost of a rep hour, $"],
  ["type_s", "Seconds to type a field"], ["confirm_s", "Seconds to confirm a field"], ["fix_s", "Seconds to repair a wrong field later"],
];

const text = (o: Record<string, number>) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, String(v)]));
const fresh = (s: Sample): State => ({ settings: text(s.defaults.settings), limits: text(s.defaults.limits), pins: {}, run: null });
function kept(s: Sample): State {
  try {
    const old = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    if (!old) return fresh(s);
    const base = fresh(s);
    return { ...base, ...old, settings: { ...base.settings, ...old.settings }, limits: { ...base.limits, ...old.limits } };
  } catch { return fresh(s); }
}
function numbers(o: Record<string, string>): Record<string, number> | null {
  const out = Object.fromEntries(Object.entries(o).map(([k, v]) => [k, v.trim() === "" ? NaN : Number(v)]));
  return Object.values(out).every(Number.isFinite) ? out : null;
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [state, setState] = useState<State | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [changed, setChanged] = useState<string[] | null>(null);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  const [open, setOpen] = useState<{ field: string; option: string } | null>(null);
  const last = useRef<Plan | null>(null);
  const evidence = useRef<HTMLDivElement>(null);

  const load = () => {
    setError("");
    get<Sample>("/api/sample").then((s) => { setSample(s); setState(kept(s)); }).catch((e) => setError(e.message));
  };
  useEffect(load, []);

  useEffect(() => {
    if (!state || !sample) return;
    const settings = numbers(state.settings), limits = numbers(state.limits);
    if (!settings || !limits) { setError("One of the boxes is empty or not a number. The plan below is the last good one."); return; }
    const stop = new AbortController();
    const wait = setTimeout(() => {
      post<Plan>("/api/plan", { settings, limits, pins: state.pins, run: state.run && { csv: state.run.csv } }, stop.signal)
        .then((p) => {
          if (stop.signal.aborted) return;
          if (last.current) setChanged(changes(last.current, p, sample.fields));
          last.current = p;
          setPlan(p); setError("");
          try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: the page works, it only forgets on reload */ }
        })
        .catch((e) => { if (!stop.signal.aborted) setError(last.current ? `${e.message} The plan below is the last good one.` : e.message); });
    }, 200);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [state, sample]);

  if (!sample || !state || !plan)
    return <main><h1>Which call notes may go into the CRM without a rep checking?</h1>
      <p>{error ? <>{error} <button onClick={load}>Try again</button></> : "Scoring the 40 sample calls..."}</p></main>;

  const set = (part: "settings" | "limits", key: string, value: string) =>
    setState((s) => s && { ...s, [part]: { ...s[part], [key]: value } });
  const pin = (field: string, option: string | null) => setState((s) => {
    if (!s) return s;
    const pins = { ...s.pins };
    if (option) pins[field] = option; else delete pins[field];
    return { ...s, pins };
  });
  const setRun = (run: Run | null) => {
    if (!run && open?.option.includes("run")) setOpen(null);
    setState((s) => s && {
      ...s, run, settings: run ? { ...s.settings, run_price: run.price } : s.settings,
      pins: run ? s.pins : Object.fromEntries(Object.entries(s.pins).filter(([, v]) => !v.includes("run"))),
    });
  };
  const show = (field: string, option: string) => {
    setOpen({ field, option });
    setTimeout(() => evidence.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
  };
  const reset = () => { last.current = null; setChanged(null); setOpen(null); setState(fresh(sample)); sessionStorage.removeItem(KEY); setRound((n) => n + 1); };

  const box = ([key, label]: string[]) => (
    <label key={key}>{label}
      <input type="number" inputMode="decimal" min="0" step="any" value={state.settings[key]} onChange={(e) => set("settings", key, e.target.value)} />
    </label>
  );
  const named = (m: Mode) => Object.keys(plan.fields).filter((f) => plan.fields[f].mode === m).map((f) => sample.fields[f]);
  const gain = plan.total - plan.free.total;
  const room = Math.ceil(plan.free.bill);
  const all: Record<string, Sample["answers"][string]> = { ...sample.answers, ...(plan.run ? { run: plan.run.answers } : {}) };

  return (
    <main>
      <header>
        <div>
          <h1>Which call notes may go into the CRM without a rep checking?</h1>
          <p>For the person who has to roll out an AI tool that reads sales calls and fills six CRM fields. Decide field by field: is a plain
            rule enough, which model is worth its bill, and where must the rep confirm?
            <b> Press Beta, then Full rollout, and see what changes.</b></p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <section className="controls" aria-label="Rollout">
        <div className="pair">
          <span>Who gets it</span>
          <div>
            {[["150", "Beta: 150 reps"], ["2500", "Full rollout: 2,500 reps"]].map(([n, label]) => (
              <button key={n} className={state.settings.reps === n ? "on" : ""} aria-pressed={state.settings.reps === n}
                onClick={() => set("settings", "reps", n)}>{label}</button>
            ))}
          </div>
        </div>
        {MAIN.map(box)}
        <details><summary>Prices, tokens and rep time</summary>
          <p>These are starting values, not quotes. Put in your own contract prices.</p>
          <div className="grid">{MORE.map(box)}</div>
        </details>
      </section>
      {error && <p className="error" role="alert">{error}</p>}

      <section className={"verdict" + (plan.over_budget ? " bad" : "")} aria-live="polite">
        <h2>{plan.over_budget ? "Your fixed choices do not fit the budget" : "Ship it like this"}</h2>
        <p className="big">
          {named("auto").length} of 6 fields {named("auto").length === 1 ? "writes itself" : "write themselves"}. {named("confirm").length > 0 && `The rep must confirm ${list(named("confirm"))}. `}
          {named("hand").length > 0 && `The rep types ${list(named("hand"))}. `}
          The models cost {money(plan.bill)} of {money(plan.budget)} a month.
        </p>
        {gain > 1 && !plan.over_budget && <p className="advice">
          <strong>Ask for a bigger budget.</strong> {money(room)} a month for models instead of {money(plan.budget)} would
          save {money(gain)} a month in all, because reps spend less time on notes. <button onClick={() => set("settings", "budget", String(room))}>Raise the budget to {money(room)}</button>
        </p>}
        {plan.over_budget && <p className="advice">With your choices the best plan needs {money(room)} a month for models. Raise the budget, or let the plan choose again in one of the rows below.</p>}
        {changed && <div className="changed"><strong>Since your last change:</strong>{" "}
          {changed.length ? <ul>{changed.map((c) => <li key={c}>{c}</li>)}</ul> : "the same routes stay best."}</div>}
        <div className="scroll"><table className="compare">
          <thead><tr><th>A month at {Math.round(plan.calls_month).toLocaleString("en-US")} calls</th><th>Model bill</th><th>Rep time on notes</th><th>Both in $</th></tr></thead>
          <tbody>
            {([["Reps type it all", plan.compare.hand], ["Large model for every field", plan.compare.large], ["This plan", plan]] as const).map(([name, m]) => (
              <tr key={name} className={name === "This plan" ? "ours" : ""}><td>{name}</td>
                <td className={m.bill > plan.budget ? "wrong" : ""}>{money(m.bill)}{m.bill > plan.budget && " (over budget)"}</td><td>{hours(m.hours)}</td><td>{money(m.total)}</td></tr>
            ))}
          </tbody></table></div>
        <p className="small">{money(plan.reading)} of the bill pays for reading the calls: the small model reads {plan.reads.small} of {plan.n}
          {" "}and the large one {plan.reads.large} of {plan.n}{plan.run ? `, the added run ${plan.reads.run} of ${plan.n}` : ""}. A call is paid for once per model, however many fields are asked.</p>
        {plan.unseen_upper > 0 && <p><b>What {plan.n} calls cannot rule out:</b> {unseen(plan)}</p>}
      </section>

      <Matrix plan={plan} names={sample.fields} limits={state.limits} setLimit={(f, v) => set("limits", f, v)} open={open} show={show} pin={pin} />
      <div ref={evidence}>
        {open && plan.fields[open.field].options.some((o) => o.option === open.option) &&
          <Evidence field={open.field} option={open.option} plan={plan} sample={sample} all={all} pin={pin} close={() => setOpen(null)} />}
      </div>
      <TryCall key={`try${round}`} plan={plan} sample={sample} />
      <AddRun key={`run${round}`} run={state.run} result={plan.run} setRun={setRun} />

      <footer>
        <p>The calls, people, companies and products are invented. The rules run on this server. The answers of the small and the large model
          are real: two hosted models of different size read these 40 calls once, on 1 January 2027, without seeing the labels. Your
          numbers will differ, so add a run from your own model. What you enter stays in this browser tab; the server only works it out.</p>
      </footer>
    </main>
  );
}
