import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import Mail from "./Mail";
import Own from "./Own";
import { Bar, Chip, Num } from "./Parts";
import StepDetail from "./StepDetail";
import type { Plan, Setup, State, StepId } from "./types";
import { addRule, dropRule, euro, fresh, next, openMonth, readSaved } from "./view";

const SAVED = "model-or-lookup-bench";
const TABS = [["plan", "The plan"], ["mail", "Try a mail"], ["sheet", "Client sheet"], ["own", "Your own numbers"]] as const;
type Tab = (typeof TABS)[number][0];
const tabNow = (): Tab => TABS.find(([id]) => `#${id}` === location.hash)?.[0] ?? "plan";

export default function App() {
  const [setup, setSetup] = useState<Setup | null>(null);
  const [state, setState] = useState<State | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [tab, setTab] = useState<Tab>(tabNow);
  const [open, setOpen] = useState<StepId | null>(null);
  const [copied, setCopied] = useState("");
  const jump = useRef(false);

  useEffect(() => {
    const go = () => { setTab(tabNow()); window.scrollTo(0, 0); };
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, []);

  useEffect(() => {
    if (setup) return;
    call<Setup>("setup").then((s) => {
      let saved: string | null = null;
      try { saved = localStorage.getItem(SAVED); } catch { /* private window */ }
      setSetup(s); setState(readSaved(saved, s)); setError("");
    }, (e) => setError(e.message));
  }, [attempt]);

  useEffect(() => {
    if (!state) return;
    try { localStorage.setItem(SAVED, JSON.stringify(state)); } catch { /* private window */ }
    let live = true;
    const wait = setTimeout(() => call<Plan>("plan", state)
      .then((p) => { if (live) { setPlan(p); setError(""); } }, (e) => live && setError(e.message)), 120);
    return () => { live = false; clearTimeout(wait); };
  }, [state, attempt]);

  useEffect(() => {
    if (!jump.current || !open) return;
    jump.current = false;
    document.getElementById(`step-${open}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [open, plan]);

  const reset = useCallback(() => {
    if (!setup) return;
    setState(fresh(setup)); setOpen(null); setError(""); location.hash = "plan";
  }, [setup]);

  const head = (
    <header>
      <div>
        <h1>Model, lookup or clerk?</h1>
        <p>For the engineer who automates a client's work. Test each step on past cases: is a plain lookup enough, does it need a language model, or should a person keep it?</p>
      </div>
      <button onClick={reset} disabled={!setup}>Reset sample data</button>
    </header>
  );
  const trouble = error && (
    <p className="error bar-msg" role="alert">{error} <button onClick={() => setAttempt(attempt + 1)}>Try again</button></p>
  );
  if (!setup || !state || !plan) return <>{head}{trouble || <p className="bar-msg">Replaying the orders.</p>}</>;

  const n = next(plan), t = plan.totals;
  const act = () => {
    if (n.do === "mistake") { jump.current = true; setOpen(null); setTimeout(() => setOpen(n.found.kind)); }
    else if (n.do === "check") { setOpen(null); setState((s) => s && openMonth(s, n.month)); }
    else location.hash = "sheet";
  };
  const spent = !plan.proven && state.opened.length > 0;
  const money = (k: keyof State["money"]) => (v: number) => setState({ ...state, money: { ...state.money, [k]: v } });
  return (
    <>
      {head}
      <nav>{TABS.map(([id, label]) => <a key={id} href={`#${id}`} aria-current={tab === id ? "page" : undefined}>{label}</a>)}</nav>
      {trouble}
      {tab === "plan" && (
        <main>
          <p className="client"><b>The client (invented):</b> a plumbing wholesaler. Its sales desk types emailed orders into the order system,
            {" "}{state.money.volume.toLocaleString("en-GB")} a month. Each mail holds five things to find. Below, past orders are read again by a plain
            lookup or rule and by a model, and compared with what the desk entered.</p>

          <section className={`next ${n.do}`}>
            <div><h2>{n.title}</h2><p>{n.text}</p></div>
            <button className="main" onClick={act}>{n.button}</button>
          </section>

          <ol className="months" aria-label="Months of past orders">
            {plan.months.map((m) => (
              <li key={m.index} className={m.state}>
                <b>{m.name}</b> {m.orders} orders, {{ practice: "used to write rules", proof: "opened after the rules were fixed", unopened: "not opened" }[m.state]}
              </li>
            ))}
          </ol>
          {spent && <p className="note">A rule changed after {plan.basis[plan.basis.length - 1]} was opened. That month helped to write the rule, so it no longer proves it.</p>}
          {plan.changed.length > 0 && (
            <div className="note changed"><b>The check changed the plan.</b>
              <ul>{plan.changed.map((c) => <li key={c.step}>{c.name}: {c.was.toLowerCase()} → <b>{c.now.toLowerCase()}</b></li>)}</ul>
            </div>
          )}

          <div className="steps">
            <h2>Who does each step {plan.proven ? <span className="tag ok">checked on {plan.basis.join(" and ")}</span> : <span className="tag">proposal, not checked</span>}</h2>
            {plan.steps.map((s) => {
              const found = plan.repeated.find((r) => r.kind === s.id);
              return (
                <div key={s.id} id={`step-${s.id}`} className={`step ${open === s.id ? "open" : ""} ${found ? "hot" : ""}`}>
                  <button className="row" aria-expanded={open === s.id} onClick={() => setOpen(open === s.id ? null : s.id)}>
                    <span className="name"><b>{s.name}</b>{found && <em>same mistake {found.orders.length} times</em>}</span>
                    <span className="doer">
                      <b>{s.shape === "hand" ? "Clerk" : s.way}</b>
                      {s.rule_mode && <Chip mode={s.rule_mode} />}{s.model_mode && <Chip mode={s.model_mode} />}{s.shape === "hand" && <Chip mode="hand" />}
                    </span>
                    <span className="bars"><Bar who={s.plain} r={s.rule} n={s.n} /><Bar who="Model" r={s.model} n={s.n} /></span>
                    <span className="cost"><b>{euro(s.month)}</b> a month<small>{euro(s.hand_month)} by hand</small></span>
                    <span className="more" aria-hidden="true">{open === s.id ? "Close" : "Open"}</span>
                  </button>
                  {open === s.id && (
                    <StepDetail step={s} state={state} setup={setup} found={found}
                      onPrices={(v) => setState({ ...state, steps: { ...state.steps, [s.id]: v } })}
                      onAdd={(r) => { setState({ ...state, rules: addRule(state.rules, r) }); setOpen(null); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
                  )}
                </div>
              );
            })}
          </div>

          <section className="totals">
            <div><b>{euro(t.hand)}</b><span>a month with the clerk doing it all, {t.hand_minutes.toFixed(1)} minutes an order</span></div>
            <div><b>{euro(t.plan)}</b><span>a month with this plan, {t.plan_minutes.toFixed(1)} clerk minutes an order. The risk of a mistake is in the price.</span></div>
            <div><b className={t.model_wrong ? "bad" : ""}>{t.model_wrong} of {plan.orders}</b><span>orders entered wrong, unseen, if the model did every step and nobody looked. This plan: {t.plan_wrong}.{t.model_wrong ? "" : " None seen is not none possible: open a step for the careful count."}</span></div>
          </section>

          <section className="foot two">
            <div>
              <h4>House rules</h4>
              {plan.rules.length ? <ul className="rules">{plan.rules.map((r) => (
                <li key={r.says}>{r.says} <button aria-label={`Remove: ${r.says}`} onClick={() => setState({ ...state, rules: dropRule(state.rules, r.rule) })}>Remove</button></li>
              ))}</ul> : <p>None yet. Open <b>Item</b> or <b>Delivery date</b> to test one.</p>}
            </div>
            <div>
              <h4>The client's numbers</h4>
              <div className="prices">
                <Num label="Orders a month" value={state.money.volume} min={1} max={1_000_000} onChange={money("volume")} />
                <Num label="Clerk, an hour" unit="€" value={state.money.hourly} min={1} max={1000} onChange={money("hourly")} />
                <Num label="Mistakes a confirming clerk misses" unit="%" value={Math.round(state.money.slip * 1000) / 10} min={0} max={100} onChange={(v) => money("slip")(v / 100)} />
                <Num label="Model reads one mail, paid per step" unit="€" value={state.money.model_price} min={0} max={100} onChange={money("model_price")} />
              </div>
            </div>
          </section>
          <p className="fine">Model answers were recorded once, on 1 January 2027: a hosted language model read the 360 mails in batches, with the same instructions
            the app uses. Mails, customers and prices are invented.</p>
        </main>
      )}
      {tab === "mail" && <Mail state={state} setup={setup} />}
      {tab === "own" && <Own state={state} />}
      {tab === "sheet" && (
        <main>
          <h2>Client sheet</h2>
          <p>The plan on one page, for the person who has to agree to it.</p>
          <button className="main" onClick={() => {
            const done = (m: string) => { setCopied(m); setTimeout(() => setCopied(""), 2500); };
            (navigator.clipboard?.writeText(plan.sheet) ?? Promise.reject()).then(() => done("Copied."), () => done("Copying is blocked here. Select the text below."));
          }}>Copy the sheet</button> <span role="status">{copied}</span>
          <pre className="paper">{plan.sheet}</pre>
        </main>
      )}
    </>
  );
}
