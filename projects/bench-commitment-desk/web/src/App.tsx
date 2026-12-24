import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, get, post } from "./api";
import AskPanel from "./AskPanel";
import Board from "./Board";
import { EngineerDialog, IntakeDialog, RulesDialog, SheetsDialog, WorkDialog } from "./Dialogs";
import type { Answer, BestSet, OptionKey, Plan, Repair, Schedule, Unlock } from "./types";
import { day, money, optionName, VERDICT } from "./view";

const STORE = "bench-commitment-desk";
const stored = (): Plan | null => { try { return JSON.parse(localStorage.getItem(STORE) ?? "null"); } catch { return null; } };
const store = (p: Plan) => { try { localStorage.setItem(STORE, JSON.stringify(p)); } catch { /* private mode: the plan lasts as long as the tab */ } };
type Dialog = { kind: "engineer" | "work"; id: string } | { kind: "intake" | "sheets" | "rules" };

export default function App() {
  const [plan, setPlan] = useState<Plan>();
  const [today, setToday] = useState<Schedule>();
  const [past, setPast] = useState<Plan[]>([]);
  const [answers, setAnswers] = useState<Record<string, Answer>>({});
  const [unlocks, setUnlocks] = useState<Record<string, Unlock>>({});
  const [askId, setAskId] = useState("");
  const [option, setOption] = useState<OptionKey | "today">("asked");
  const [best, setBest] = useState<BestSet>();
  const [repair, setRepair] = useState<Repair>();
  const [dialog, setDialog] = useState<Dialog>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [failed, setFailed] = useState<string[]>([]);
  const version = useRef(0);
  const panel = useRef<HTMLDivElement>(null);

  /** Shows a plan once the server accepts it. Returns the reason when it does not. */
  const open = useCallback(async (next: Plan, before?: Plan): Promise<string> => {
    try { await load(next, before); return ""; } catch (e) { return (e as Error).message; }
  }, []);
  const load = async (next: Plan, before?: Plan) => {
    const mine = ++version.current;
    const board = await post<Schedule>("board", { plan: next });
    if (mine !== version.current) return;
    setPlan(next); setToday(board); setAnswers({}); setUnlocks({}); setBest(undefined); setRepair(undefined); setError(""); setDone(""); setFailed([]);
    if (before) setPast((p) => [...p.slice(-19), before]);
    // What a change does to the promised dates is said at the top. The wait lets a closing dialog give the focus back first.
    if (before) setTimeout(() => window.scrollTo({ top: 0 }), 60);
    setAskId((id) => (next.asks.some((a) => a.id === id) ? id : next.asks[0]?.id ?? ""));
    store(next);
    for (const a of next.asks) {
      post<Answer>("answer", { plan: next, ask_id: a.id }).then(
        (r) => { if (mine === version.current) setAnswers((x) => ({ ...x, [a.id]: r })); },
        (e: Error) => { if (mine === version.current) { setError(e.message); setFailed((x) => [...x, a.id]); } });
    }
  };

  const start = useCallback(async () => {
    const mine = stored();
    setError("");
    try {
      if (mine) {
        try { return await load(mine); } catch (e) { if (!(e as ApiError).refused) throw e; }
      }
      await load(await get<Plan>("sample"));
      if (mine) setError("The plan kept in this browser could not be read, so this is the sample.");
    } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { void start(); }, [start]);

  if (!plan || !today) return <main><h1>Bench commitment desk</h1><p>{error || "Loading the bench…"}</p>{error && <button onClick={() => start()}>Try again</button>}</main>;

  const save = (next: Plan) => open(next, plan);
  const act = async (name: string, work: () => Promise<void>) => {
    setBusy(name); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  };
  /** Drops an answer that arrives after the plan has changed. */
  const fresh = async <T,>(asked: Promise<T>, use: (answer: T) => unknown) => {
    const mine = version.current;
    const got = await asked.catch((e) => { if (mine === version.current) throw e; });
    if (got !== undefined && mine === version.current) await use(got as T);
  };
  const adopt = async (next: Plan, said: string) => { const e = await save(next); if (e) setError(e); else { setDone(said); setOption("asked"); } };
  const ask = plan.asks.find((a) => a.id === askId);
  const answer = answers[askId];
  const chosen = option === "today" ? undefined : answer?.options.find((o) => o.key === option);
  const missed = today.engagements.filter((g) => g.promised && g.windows_late);
  const promised = today.engagements.filter((g) => g.promised).length;
  const nameOf = (id: string) => { const a = plan.asks.find((x) => x.id === id); return a ? `${a.customer}: ${a.title}` : id; };
  const shownTitle = chosen && ask ? `if you take ${ask.customer}, ${optionName(chosen.key, ask.requested_owner).replace(/^./, (c) => c.toLowerCase())}` : "as it stands today";

  return (
    <main>
      <header className="top">
        <div><h1>Can we say yes without breaking a date we already promised?</h1>
          <p>For the head of an insurance software delivery team, when Sales, Customer Success and Product want the same engineers. {plan.engineers.length} engineers, 13 weeks from {day(plan.start)} {plan.start.slice(0, 4)}. The sample is invented.</p></div>
        <div className="row">
          <button onClick={() => setDialog({ kind: "intake" })}>Paste an ask</button>
          <button onClick={() => setDialog({ kind: "sheets" })}>Your own plan</button>
          <button onClick={() => setDialog({ kind: "rules" })}>House rules</button>
          <button disabled={!past.length} onClick={async () => { const e = await open(past[past.length - 1]); if (e) setError(e); else setPast(past.slice(0, -1)); }}>Undo</button>
          <button onClick={() => act("reset", async () => { const e = await open(await get<Plan>("sample"), plan); if (e) throw new Error(e); setOption("asked"); setAskId("quillmoor"); })}>Reset sample data</button>
        </div>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {done && <p className="done" role="status">✓ {done}</p>}

      <section className={`card status ${missed.length ? "broken" : ""}`}>
        {missed.length === 0 ? <p><b>{promised ? `✓ All ${promised} promised dates are met today.` : "✓ No date is promised yet."}</b> {plan.asks.length > 0 && <>The asks below compete for the same people. <b>Pick an ask, compare the three plans for it, then commit one.</b></>}</p> : (
          <>
            <p><b>✕ {missed.length} promised date{missed.length > 1 ? "s" : ""} will be missed.</b> {missed.map((g) => `${g.label}, ${day(g.due)}: ${g.blocked.join("; ") || g.why}.`).join(" ")}</p>
            {!repair && <button className="primary" disabled={!!busy} onClick={() => act("repair", () => fresh(post<Repair>("repair", { plan }), setRepair))}>{busy === "repair" ? "Looking…" : "Find the smallest fix"}</button>}
            {repair && (
              <div className="found">
                <b>{repair.fixed ? `Fixed with ${repair.changes.length} change${repair.changes.length > 1 ? "s" : ""}:` : "No set of up to three changes brings every date back."}</b>
                <ul>{repair.changes.map((c) => <li key={c.text}>{c.text}</li>)}
                  {repair.still_broken.map((b) => <li key={b.id}>Renegotiate {b.label}: {day(b.due)} becomes {day(b.lands_on)}. {b.blocked.join("; ") || b.why}</li>)}</ul>
                {repair.changes.length > 0 && <button className="primary" disabled={!!busy} onClick={() => act("fix", () => adopt(repair.plan, repair.fixed ? "Fix applied. Every promised date is met again." : "Changes applied. The dates listed still need a call."))}>Apply this fix</button>}
              </div>)}
          </>)}
      </section>

      <div className="desk">
        <section className="card asks">
          <h2>Asked for this week</h2>
          {plan.asks.length === 0 && <p>No open asks. Press “Paste an ask”, or “Reset sample data” to start again.</p>}
          <ul>{plan.asks.map((a) => {
            const r = answers[a.id];
            return (
              <li key={a.id}><button aria-pressed={a.id === askId} onClick={() => {
                setAskId(a.id); setOption("asked");
                if (window.matchMedia("(max-width: 900px)").matches) requestAnimationFrame(() => panel.current?.scrollIntoView({ block: "start" }));
              }}>
                <small>{a.requested_by || "Ask"}, by {day(a.due)}, {money(a.value)}</small>
                <b>{a.customer}: {a.title}</b>
                <span>{r ? <><span className={`verdict ${r.verdict}`}>{VERDICT[r.verdict]}</span> {r.headline}</> : failed.includes(a.id) ? "Not checked" : "Checking…"}</span></button></li>);
          })}</ul>
          {plan.asks.length > 1 && <button disabled={!!busy} onClick={() => act("best", () => fresh(post<BestSet>("best-set", { plan }), setBest))}>{busy === "best" ? "Trying the combinations, up to 45 seconds…" : "Which should we take together?"}</button>}
          {best && (
            <div className="found"><b>{best.take.length ? `Take ${best.take.length}, worth ${money(best.value)}, for ${money(best.internal_cost)} of internal delay:` : "Take none of them now."}</b>
              <ul>{best.take.map((id) => <li key={id}>{nameOf(id)}</li>)}</ul>
              {best.left.map((l) => <p key={l.id}><b>Leave out {l.label}.</b> With the others taken: {l.headline}</p>)}
              {!best.complete && <p className="note">Stopped at the time limit, so a better set may exist.</p>}
              {best.take.length > 0 && <button className="primary" disabled={!!busy} onClick={() => act("take", () => adopt(best.plan, `${best.take.length} asks committed.`))}>Commit this set</button>}</div>)}
        </section>
        {ask && <div ref={panel}><AskPanel key={`${askId}-${option}-${plan.asks.length}`} ask={ask} answer={answer} option={option === "today" ? "asked" : option} setOption={setOption} busy={busy}
          onEdit={() => setDialog({ kind: "work", id: ask.id })} unlock={unlocks[askId]} onRetry={failed.includes(askId) ? () => void act("retry", async () => { const e = await open(plan); if (e) setError(e); }) : undefined}
          onUnlock={() => act("unlock", () => fresh(post<Unlock>("unlock", { plan, ask_id: askId }), (u) => setUnlocks((x) => ({ ...x, [askId]: u }))))}
          onCommit={(agreed) => act("commit", () => fresh(post<Plan>("commit", { plan, ask_id: askId, option: option === "today" ? "asked" : option, agreed }),
            (next) => adopt(next, `${ask.customer}: ${ask.title} is committed. The other asks are checked again against the new plan.`)))} /></div>}
      </div>
      {ask && answer && answer.options.length > 0 && <div className="row"><span>The two tables below show the plan {shownTitle}.</span>
        <button onClick={() => setOption(option === "today" ? "asked" : "today")}>{option === "today" ? "Show it with this ask" : "Show today's plan"}</button></div>}
      <Board plan={plan} shown={chosen?.schedule ?? today} today={today} askId={chosen ? askId : undefined} title={shownTitle}
        onEngineer={(id) => setDialog({ kind: "engineer", id })} onWork={(id) => setDialog({ kind: "work", id })} />

      {dialog?.kind === "engineer" && <EngineerDialog plan={plan} name={dialog.id} save={save} onClose={() => setDialog(undefined)} />}
      {dialog?.kind === "work" && <WorkDialog plan={plan} id={dialog.id} save={save} onClose={() => setDialog(undefined)} />}
      {dialog?.kind === "rules" && <RulesDialog plan={plan} save={save} onClose={() => setDialog(undefined)} />}
      {dialog?.kind === "sheets" && <SheetsDialog plan={plan} save={save} onClose={() => setDialog(undefined)} />}
      {dialog?.kind === "intake" && <IntakeDialog plan={plan} save={save} onClose={() => setDialog(undefined)} onAdded={(id) => { setAskId(id); setOption("best"); }} />}
    </main>
  );
}
