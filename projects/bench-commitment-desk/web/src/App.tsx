import { useCallback, useEffect, useRef, useState } from "react";
import { get, post } from "./api";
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
  const version = useRef(0);

  /** Shows a plan once the server accepts it. Returns the reason when it does not. */
  const open = useCallback(async (next: Plan, before?: Plan): Promise<string> => {
    const mine = ++version.current;
    let board: Schedule;
    try { board = await post<Schedule>("board", { plan: next }); } catch (e) { return (e as Error).message; }
    if (mine !== version.current) return "";
    setPlan(next); setToday(board); setAnswers({}); setUnlocks({}); setBest(undefined); setRepair(undefined); setError(""); setDone("");
    if (before) setPast((p) => [...p.slice(-19), before]);
    setAskId((id) => (next.asks.some((a) => a.id === id) ? id : next.asks[0]?.id ?? ""));
    store(next);
    for (const a of next.asks) {
      post<Answer>("answer", { plan: next, ask_id: a.id }).then(
        (r) => { if (mine === version.current) setAnswers((x) => ({ ...x, [a.id]: r })); },
        (e: Error) => { if (mine === version.current) setError(e.message); });
    }
    return "";
  }, []);

  const start = useCallback(async () => {
    const mine = stored();
    if (mine && !(await open(mine))) return;
    try { setError(await open(await get<Plan>("sample"))); } catch (e) { setError((e as Error).message); }
  }, [open]);
  useEffect(() => { void start(); }, [start]);

  if (!plan || !today) return <main><h1>Bench commitment desk</h1><p>{error || "Loading the bench…"}</p>{error && <button onClick={() => start()}>Try again</button>}</main>;

  const save = (next: Plan) => open(next, plan);
  const act = async (name: string, work: () => Promise<void>) => {
    setBusy(name); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); }
    setBusy("");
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
          <p>Bench commitment desk for an insurance software delivery team. Week of {day(plan.start)} {plan.start.slice(0, 4)}, {plan.engineers.length} engineers, 13 weeks. All names are invented.</p></div>
        <div className="row">
          <button onClick={() => setDialog({ kind: "intake" })}>Paste an ask</button>
          <button onClick={() => setDialog({ kind: "sheets" })}>Your own plan</button>
          <button onClick={() => setDialog({ kind: "rules" })}>House rules</button>
          <button disabled={!past.length} onClick={async () => { const e = await open(past[past.length - 1]); if (e) setError(e); else setPast(past.slice(0, -1)); }}>Undo</button>
          <button onClick={() => act("reset", async () => { const e = await open(await get<Plan>("sample")); if (e) throw new Error(e); setPast([]); setOption("asked"); setAskId("quillmoor"); })}>Reset sample data</button>
        </div>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {done && <p className="done" role="status">✓ {done}</p>}

      <section className={`card status ${missed.length ? "broken" : ""}`}>
        {missed.length === 0 ? <p><b>✓ All {promised} promised dates are met today.</b> The asks below compete for the same people.</p> : (
          <>
            <p><b>✕ {missed.length} promised date{missed.length > 1 ? "s" : ""} will be missed.</b> {missed.map((g) => `${g.label}, ${day(g.due)}: ${g.blocked.join("; ") || g.why}.`).join(" ")}</p>
            {!repair && <button className="primary" disabled={!!busy} onClick={() => act("repair", async () => setRepair(await post<Repair>("repair", { plan })))}>{busy === "repair" ? "Looking…" : "Find the smallest fix"}</button>}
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
          {plan.asks.length === 0 && <p>No open asks. Paste one, or reset the sample data.</p>}
          <ul>{plan.asks.map((a) => {
            const r = answers[a.id];
            return (
              <li key={a.id}><button aria-pressed={a.id === askId} onClick={() => { setAskId(a.id); setOption("asked"); }}>
                <small>{a.requested_by || "Ask"}, by {day(a.due)}, {money(a.value)}</small>
                <b>{a.customer}: {a.title}</b>
                <span>{r ? <><span className={`verdict ${r.verdict}`}>{VERDICT[r.verdict]}</span> {r.headline}</> : "Checking…"}</span></button></li>);
          })}</ul>
          {plan.asks.length > 1 && <button disabled={!!busy} onClick={() => act("best", async () => setBest(await post<BestSet>("best-set", { plan })))}>{busy === "best" ? "Trying every combination…" : "Which should we take together?"}</button>}
          {best && (
            <div className="found"><b>{best.take.length ? `Take ${best.take.length}, worth ${money(best.value)}, for ${money(best.internal_cost)} of internal delay:` : "Take none of them now."}</b>
              <ul>{best.take.map((id) => <li key={id}>{nameOf(id)}</li>)}</ul>
              {best.left.map((l) => <p key={l.id}><b>Leave out {l.label}.</b> With the others taken: {l.headline}</p>)}
              {!best.complete && <p className="note">Stopped at the time limit, so a better set may exist.</p>}
              {best.take.length > 0 && <button className="primary" disabled={!!busy} onClick={() => act("take", () => adopt(best.plan, `${best.take.length} asks committed.`))}>Commit this set</button>}</div>)}
        </section>
        {ask && <AskPanel key={`${askId}-${option}-${plan.asks.length}`} ask={ask} answer={answer} option={option === "today" ? "asked" : option} setOption={setOption} busy={busy}
          onEdit={() => setDialog({ kind: "work", id: ask.id })} unlock={unlocks[askId]}
          onUnlock={() => act("unlock", async () => { const u = await post<Unlock>("unlock", { plan, ask_id: askId }); setUnlocks((x) => ({ ...x, [askId]: u })); })}
          onCommit={(agreed) => act("commit", async () => {
            const next = await post<Plan>("commit", { plan, ask_id: askId, option: option === "today" ? "asked" : option, agreed });
            await adopt(next, `${ask.customer}: ${ask.title} is committed. The other asks were checked again against the new plan.`);
          })} />}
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
