import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Orders, StepPrices, Verdict } from "./Parts";
import type { OrderRow, Repeated, Rule, Setup, State, Step, StepMoney, Trial } from "./types";
import { count, euro, firstTry, intoView } from "./view";

const GROUPS = [
  ["broken", "Right before, wrong with this rule"], ["fixed", "Right with this rule, not before"],
  ["stopped", "Wrong before, now goes to the clerk"], ["asked", "Right before, now goes to the clerk"],
] as const;

function RuleForm({ step, state, setup, found, onAdd }: {
  step: Step; state: State; setup: Setup; found?: Repeated; onAdd: (r: Rule) => void;
}) {
  const kind = step.id as Rule["kind"];
  const blank: Rule = { kind, customer: null, written: kind === "item" ? "BV-15" : null, enter: kind === "item" ? "IV-15" : "month_first" };
  const [rule, setRule] = useState<Rule>(found ? firstTry(found) : blank);
  const [trial, setTrial] = useState<Trial | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const outcome = useRef<HTMLDivElement>(null);
  useEffect(() => { if (trial) intoView(outcome.current); }, [trial]);
  const change = (r: Partial<Rule>) => { turn.current++; setBusy(false); setRule({ ...rule, ...r }); setTrial(null); setError(""); };
  const test = async () => {
    const mine = ++turn.current;
    setBusy(true); setError("");
    try {
      const t = await call<Trial>("try", { ...state, rule });
      if (mine === turn.current) setTrial(t);
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    }
    if (mine === turn.current) setBusy(false);
  };
  const n = (k: keyof Trial["changes"]) => trial?.changes[k].length ?? 0;
  return (
    <section className="ruleform">
      <h4>{found ? `${found.name}: the same mistake ${found.orders.length} times` : "Add a house rule"}</h4>
      <p>A house rule is something only the desk knows. Test it on every order already opened before you add it.</p>
      <div className="ruleline">
        <label>When
          <select aria-label="Who writes it" value={rule.customer ?? ""} onChange={(e) => change({ customer: e.target.value || null })}>
            <option value="">any customer</option>
            {setup.accounts.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        </label>
        {kind === "item" ? (
          <>
            <label>writes
              <select aria-label="Code written" value={rule.written ?? ""} onChange={(e) => change({ written: e.target.value })}>
                {setup.items.map((i) => <option key={i.code} value={i.code}>{i.code} {i.name}</option>)}
              </select>
            </label>
            <label>then
              <select aria-label="Code to enter" value={rule.enter} onChange={(e) => change({ enter: e.target.value })}>
                <option value="ask">ask the clerk</option>
                {setup.items.map((i) => <option key={i.code} value={i.code}>enter {i.code} {i.name}</option>)}
              </select>
            </label>
          </>
        ) : (
          <label>writes a date in figures, then
            <select aria-label="How to read it" value={rule.enter} onChange={(e) => change({ enter: e.target.value })}>
              <option value="month_first">read the month first</option>
              <option value="ask">ask the clerk if it reads both ways</option>
            </select>
          </label>
        )}
        <button className="main" onClick={test} disabled={busy}>{busy ? "Testing" : "Test rule"}</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {trial && (
        <div className={`trial ${n("broken") ? "breaks" : "clean"}`} role="status" ref={outcome}>
          <p><b>{trial.says}.</b> On {trial.orders} opened orders this puts {n("fixed")} right and{" "}
            <b>{n("broken") ? `makes ${n("broken")} wrong that were right` : "makes none wrong"}</b>
            {n("stopped") + n("asked") > 0 && `, and sends ${n("stopped") + n("asked")} more to the clerk`}.
          </p>
          <p>This step would cost {euro(trial.month_after)} a month, was {euro(trial.month_before)}. {trial.way_before === trial.way_after
            ? `Still: ${trial.way_after}.` : `Then: ${trial.way_after}.`}</p>
          <button className={n("broken") ? "" : "main"} onClick={() => onAdd(rule)}>{n("broken") ? "Add anyway" : "Add rule"}</button>
          {n("broken") > 0 && rule.customer === null && <p>Other customers mean what they write. Pick the one customer and test again.</p>}
          {GROUPS.filter(([k]) => n(k)).map(([k, title]) => (
            <details key={k} open={k === "broken"}><summary>{title}: {n(k)}</summary><Orders rows={trial.changes[k]} plain={step.plain} /></details>
          ))}
        </div>
      )}
    </section>
  );
}

export default function StepDetail({ step, state, setup, found, onPrices, onAdd }: {
  step: Step; state: State; setup: Setup; found?: Repeated; onPrices: (s: StepMoney) => void; onAdd: (r: Rule) => void;
}) {
  const [rows, setRows] = useState<OrderRow[] | null>(null);
  const [show, setShow] = useState<"wrong" | "all">("wrong");
  const [error, setError] = useState("");
  const evidence = JSON.stringify([step.id, state.rules, state.opened]);
  useEffect(() => {
    let live = true;
    setRows(null); setError("");
    call<{ rows: OrderRow[] }>("orders", { ...state, step: step.id })
      .then((r) => live && setRows(r.rows), (e) => live && setError(e.message));
    return () => { live = false; };
  }, [evidence]);
  const wrong = rows?.filter((r) => r.rule_grade === "wrong" || r.model_grade === "wrong") ?? [];
  return (
    <div className="detail">
      {(step.id === "item" || step.id === "date") && (
        <RuleForm key={found ? found.customer + found.written + found.enter : "own"} step={step} state={state} setup={setup} found={found} onAdd={onAdd} />
      )}
      <div className="two">
        <section><h4>Why</h4><Verdict p={step} /></section>
        <section>
          <h4>What this step costs the client</h4>
          <p>A mistake here means {step.mistake_is}. Change a number and the advice is worked out again.</p>
          <StepPrices value={state.steps[step.id]} onChange={onPrices} />
        </section>
      </div>
      <section>
        <h4>The orders behind it</h4>
        <div className="pick" role="group" aria-label="Which orders">
          <button aria-pressed={show === "wrong"} onClick={() => setShow("wrong")}>Wrong answers ({wrong.length})</button>
          <button aria-pressed={show === "all"} onClick={() => setShow("all")}>All orders ({rows?.length ?? step.n})</button>
        </div>
        {error ? <p className="error" role="alert">{error}</p> : !rows ? <p>Loading the orders.</p>
          : show === "wrong" && !wrong.length ? <p>Neither way got one wrong in {count(rows.length, "order")}.</p>
            : <Orders rows={show === "wrong" ? wrong : rows} plain={step.plain} />}
      </section>
    </div>
  );
}
