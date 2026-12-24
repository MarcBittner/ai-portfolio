import { useCallback, useEffect, useState } from "react";
import * as api from "./api";
import { Decision } from "./Decision";
import { Figures } from "./Figures";
import { Note } from "./Note";
import { answer, dateText, money } from "./plan";
import type { Choice, Improved, Plan, Result } from "./types";

const STORE = "hosting-exit-notice-desk";
const VIEWS = ["Decision", "Your figures", "Decision note"] as const;
type View = (typeof VIEWS)[number];
const slug = (view: View) => view.toLowerCase().replace(/ /g, "-");
const viewInAddress = (): View => VIEWS.find((v) => `#${slug(v)}` === location.hash) ?? "Decision";
interface Change { label: string; from: Choice | null; to: Choice | null; before: number | null; after: number | null }

const read = (): Plan | null => {
  try {
    return JSON.parse(localStorage.getItem(STORE) ?? "null");
  } catch {
    return null;
  }
};
const store = (plan: Plan) => {
  try {
    localStorage.setItem(STORE, JSON.stringify(plan));
  } catch { /* a browser that keeps nothing still works until the tab closes */ }
};

export function App() {
  const [view, showView] = useState<View>(viewInAddress);
  const [plan, setPlan] = useState<Plan>();
  const [result, setResult] = useState<Result>();
  const [past, setPast] = useState<Plan[]>([]);
  const [change, setChange] = useState<Change>();
  const [found, setFound] = useState("");
  const [busy, setBusy] = useState("Working out the answer");
  const [errors, setErrors] = useState<string[]>([]);

  // The screen is in the address, so that Back returns to the last screen and Reload stays on it.
  useEffect(() => {
    const follow = () => { showView(viewInAddress()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const setView = (v: View) => { location.hash = slug(v); };

  const attempt = useCallback(async (label: string, job: () => Promise<void>) => {
    setBusy(label);
    setErrors([]);
    try {
      await job();
      return true;
    } catch (e) {
      setErrors(e instanceof api.Refused ? e.errors : ["Something went wrong in this page. Press Reset sample data."]);
      return false;
    } finally {
      setBusy("");
    }
  }, []);

  const start = useCallback((fresh: boolean) => attempt("Working out the answer", async () => {
    const saved = fresh ? null : read();
    let next = saved ?? (await api.getSample());
    let answered: Result;
    try {
      answered = await api.decide(next);
    } catch (e) {
      if (!saved || !(e instanceof api.Refused) || e.message.startsWith("The server")) throw e;
      next = await api.getSample();
      answered = await api.decide(next);
    }
    setPlan(next);
    setResult(answered);
    setPast([]);
    setChange(undefined);
    setFound("");
    store(next);
  }), [attempt]);

  useEffect(() => { void start(false); }, [start]);

  const change_ = (label: string, next: Plan, keepPast = true) => attempt("Working out the answer", async () => {
    const answered = await api.decide(next);
    if (keepPast && plan) setPast((p) => [...p.slice(-29), plan]);
    setChange({ label, from: result?.choice ?? null, to: answered.choice, before: result?.cost ?? null, after: answered.cost });
    setFound("");
    setPlan(next);
    setResult(answered);
    store(next);
  });

  const undo = () => {
    const last = past[past.length - 1];
    void change_("Undid the last change", last, false).then((ok) => ok && setPast((p) => p.slice(0, -1)));
  };

  const search = () => attempt("Trying other orders and pauses", async () => {
    const better: Improved = await api.improve(plan!);
    if (!better.steps.length) {
      setFound(`Tried ${better.tried} plans with a new order or other paused work. None was clearly cheaper than yours.`);
      return;
    }
    const answered = await api.decide(better.plan);
    setPast((p) => [...p.slice(-29), plan!]);
    setChange({ label: better.steps.join(". "), from: result!.choice, to: answered.choice, before: result!.cost, after: answered.cost });
    setFound(`Best of ${better.tried} plans tried. A search, not a proof that nothing is better.`);
    setPlan(better.plan);
    setResult(answered);
    store(better.plan);
  });

  return (
    <>
      <header className="top">
        <div className="brand">Hosting exit notice desk</div>
        <nav aria-label="Screens">
          {VIEWS.map((v) => (
            <button key={v} className="tab" aria-current={v === view ? "page" : undefined} onClick={() => setView(v)}>{v}</button>
          ))}
        </nav>
        <div className="tools">
          <button disabled={!past.length || !!busy} onClick={undo}>Undo</button>
          <button disabled={!!busy} onClick={() => { setView("Decision"); void start(true); }}>Reset sample data</button>
        </div>
      </header>
      <main aria-busy={!!busy}>
        <div className="status" role="status">{busy && <span className="busy">{busy}…</span>}</div>
        {errors.length > 0 && (
          <div className="problem" role="alert">
            {plan && <strong>Not changed.</strong>}
            <ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul>
            {!plan && <button onClick={() => void start(false)}>Try again</button>}
          </div>
        )}
        {plan && result && (
          <>
            <section className="verdict">
              <p className="intro">
                For the leader of a platform team that is moving clients from an old hosting contract to AWS.
                It tells you which answer to the notice question is safe, and what it costs.
              </p>
              <h1>Old hosting contract: do we send notice by {dateText(plan.hosting.notice_due)}?</h1>
              <p className={`answer ${result.choice ?? "none"}`}>{answer(result.choice, plan)}</p>
              <p className="when">
                Plan date {dateText(plan.as_of)}.{" "}
                {result.days_left >= 0 ? `${result.days_left} days left to decide.` : "The notice date has passed."}
              </p>
              {!change && view === "Decision" && (
                <p className="start">
                  <strong>Start here:</strong>{" "}
                  <button onClick={() => document.getElementById("changes")?.scrollIntoView({ behavior: "smooth" })}>See what would change it</button>{" "}
                  <button onClick={() => setView("Your figures")}>Use my own figures</button>
                </p>
              )}
            </section>
            {(change || found) && (
              <div className="change" role="status">
                <p>
                  {change && (
                    <>
                      <strong>{change.label}.</strong>{" "}
                      {change.from === change.to ? <>Same answer: {answer(change.to, plan)}</>
                        : <>The answer is now: <strong>{answer(change.to, plan)}</strong></>}
                      {change.before !== null && change.after !== null && ` Expected cost ${money(change.before)} → ${money(change.after)}.`}{" "}
                    </>
                  )}
                  {found}
                </p>
                <button onClick={() => { setChange(undefined); setFound(""); }}>Hide</button>
              </div>
            )}
            {view === "Decision" && <Decision plan={plan} result={result} busy={!!busy} onChange={change_} onSearch={search} />}
            <div hidden={view !== "Your figures"}><Figures active={view === "Your figures"} plan={plan} busy={!!busy} onUse={change_} attempt={attempt} /></div>
            {view === "Decision note" && <Note text={result.note} />}
          </>
        )}
      </main>
      <footer>Every company, client and figure here is invented (synthetic data). Your plan stays in this browser; the server keeps nothing.</footer>
    </>
  );
}
