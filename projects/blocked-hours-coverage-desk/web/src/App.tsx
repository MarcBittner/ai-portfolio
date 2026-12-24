import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, count, hours, money, review, TODAY, type Plan, type Review, type Step, type Tables } from "./api";
import { Case } from "./Case";
import { OwnData } from "./OwnData";
import { PlanEditor } from "./PlanEditor";
import { Sites } from "./Sites";
import { Strip } from "./Strip";
import { Tickets } from "./Tickets";

const KEY = "blocked-hours-coverage-desk-1";
type State = { plan: Plan; tables: Tables | null };
const START: State = { plan: TODAY, tables: null };

function saved(): State {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s?.plan?.starts ? { tables: s.tables ?? null, plan: { ...TODAY, ...s.plan } } : START;
  } catch { return START; }
}
const goTo = (id: string) => requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" }));

export function App() {
  const [state, setState] = useState<State>(saved);
  const [r, setR] = useState<Review | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [site, setSite] = useState("");
  const turn = useRef(0);

  const run = useCallback(async (next: State) => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const got = await review(next.plan, next.tables);
      if (mine !== turn.current) return;
      setR(got); setError(null);
      try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage is full or off: the page still works */ }
    } catch (e) { if (mine === turn.current) setError((e as Error).message); }
    finally { if (mine === turn.current) setBusy(false); }
  }, []);
  useEffect(() => { void run(state); }, []); // eslint-disable-line

  const set = (part: Partial<Plan>) => { const next = { ...state, plan: { ...state.plan, ...part } }; setState(next); void run(next); };
  const reset = () => { setState(START); setEditing(false); setSite(""); void run(START); window.scrollTo({ top: 0 }); };
  const useTables = async (tables: Tables): Promise<ApiError | null> => {
    const next = { tables, plan: { ...state.plan, starts: {} } };
    try { await review(next.plan, tables); } catch (e) { return e as ApiError; }
    setState(next); setEditing(false); setSite(""); void run(next); window.scrollTo({ top: 0 });
    return null;
  };

  return (
    <main>
      <header>
        <div><h1>Blocked hours coverage desk</h1>
          <p>For the manager of a small IT support team with staff in several time zones. Replay last month's tickets under
            another coverage plan, and see how many working hours your colleagues get back.</p></div>
        <div className="row"><button onClick={reset}>Reset sample data</button>
          <button onClick={() => { setEditing(!editing); if (!editing) goTo("own"); }}>{editing ? "Close your own tickets" : "Use your own tickets"}</button></div>
      </header>
      {error && <p className="error" role="alert">{error} <button onClick={() => void run(state)}>Try again</button></p>}
      {!r && !error && <p>Replaying the tickets…</p>}
      {r && <>
        <Banner r={r} busy={busy} plan={state.plan} own={state.tables !== null} show={(s) => { setSite(s); goTo("tickets"); }} />
        <Steps r={r} plan={state.plan} set={set} />
        <Strip r={r} />
        <Sites r={r} goal={state.plan.goal} replyHours={state.plan.reply_hours} show={(s) => { setSite(s); goTo("tickets"); }} />
        <PlanEditor r={r} plan={state.plan} set={set} />
        <Tickets r={r} site={site} setSite={setSite} />
        <Case r={r} />
      </>}
      {(editing || (error && !r)) && <OwnData tables={state.tables} apply={useTables} />}
      <footer>The sites, team, tickets, ratings and prices in the sample are invented. Your plan and tables stay in this browser and
        are sent only to be replayed. The server does not store them.</footer>
    </main>
  );
}

function Banner({ r, busy, plan, own, show }: { r: Review; busy: boolean; plan: Plan; own: boolean; show: (s: string) => void }) {
  const changed = JSON.stringify(plan) !== JSON.stringify(TODAY);
  const top = [...r.sites].sort((a, b) => b.rate - a.rate)[0];
  const green = r.replyMet >= 0.9;
  const title = {
    gap: !changed && green ? `Your reply target is met. Staff still lost ${hours(r.lost)}.` : `${r.over.join(" and ")} ${r.over.length > 1 ? "are" : "is"} still over your limit`,
    rules: "This plan breaks one of your own rules", budget: "This plan costs more than your budget",
    ok: "Each site is inside your limit",
  }[r.code];
  const first = r.bands[0], last = r.bands[2];
  return (
    <section className={`banner ${r.code}`} aria-live="polite" aria-busy={busy}>
      <small>{busy ? "Replaying…" : `${own ? "Your tickets" : "Sample tickets"}, ${count(r.weeks, "week")}, ${changed ? "with your plan" : "as covered today"}`}</small>
      <h2>{title}</h2>
      <ul>
        {r.breaks.map((b) => <li key={b}>{b}</li>)}
        <li>{Math.round(r.replyMet * 100)} percent of tickets get a first reply within {count(plan.reply_hours, "working hour")}.
          {green && r.code === "gap" && " That is why the gap does not show in your reports."}</li>
        <li>{top.site} loses the most: <b>{hours(top.rate)} a week per 100 staff</b>. Your limit is {plan.goal}.
          {" "}<button className="link" onClick={() => show(top.site)}>Show the {top.site} tickets</button></li>
        {!changed && first.rating !== null && last.rating !== null && <li>People feel it: they rate a ticket {first.rating} of 5 when it costs
          under 1 hour, and {last.rating} when it costs over 4.</li>}
        {changed && <li>Lost working time goes from {hours(r.today)} to <b>{hours(r.lost)}</b>. The plan costs {money(r.cost)} a year, and your
          budget is {money(plan.budget)}.</li>}
      </ul>
    </section>
  );
}

function Steps({ r, plan, set }: { r: Review; plan: Plan; set: (p: Partial<Plan>) => void }) {
  const [all, setAll] = useState(false);
  const chosen: [string, () => void][] = [
    ...Object.entries(plan.starts).map(([n, at]): [string, () => void] => [`${n} starts at ${at}`, () => {
      const { [n]: _, ...rest } = plan.starts; set({ starts: rest });
    }]),
    ...(plan.approval === "donor" ? [["Only apps that touch donor records need approval", () => set({ approval: "all" })] as [string, () => void]] : []),
    ...(plan.desk ? [["Outside desk for European mornings", () => set({ desk: false })] as [string, () => void]] : []),
    ...(plan.hire ? [["Specialist hired in London", () => set({ hire: false })] as [string, () => void]] : []),
    ...(plan.after !== "none" ? [[plan.after === "team" ? "Own on-call rota" : "Outside night line", () => set({ after: "none", vendor_donor: false })] as [string, () => void]] : []),
  ];
  const good = (s: Step) => !s.breaks.length && !s.overBudget && !s.oneTicket;
  const shown = all ? r.steps : r.steps.slice(0, 4);
  return (
    <section>
      <h2>What to change next, one step at a time</h2>
      <p className="hint">Each step is tried on the same tickets, on top of your plan. Steps that cost no money come first, doubtful ones last.</p>
      {chosen.length > 0 && <div className="chosen"><b>In your plan:</b>{chosen.map(([t, undo]) =>
        <span key={t}>{t} <button className="link" onClick={undo} aria-label={`Take back: ${t}`}>Take back</button></span>)}</div>}
      <ol className="steps">{shown.map((s, i) => (
        <li key={s.text}>
          <div className="saved"><b>{hours(s.saved)}</b><small>back in {count(r.weeks, "week")}</small></div>
          <div className="what"><b>{s.text}</b>
            <p>{s.cost > 0 ? `${money(s.cost)} a year${s.perHour ? `, ${money(s.perHour)} for each hour given back` : ""}.` : s.cost < 0 ? `Saves ${money(-s.cost)} a year.`
              : s.kind === "start" ? "No extra money, but it is that person's morning or evening. Ask first." : "No extra money."}
              {s.oneTicket && <span className="warn"> Rests on one ticket: “{s.oneTicket.what}”. Do not plan on that.</span>}
              {s.overBudget && <span className="warn"> Goes over your budget.</span>}
              {s.breaks.map((b) => <span key={b} className="warn"> {b}</span>)}</p></div>
          <button className={i === 0 && good(s) && r.code !== "ok" ? "main" : ""} onClick={() => set(s.change)}>Apply this step</button>
        </li>))}</ol>
      {r.steps.length === 0 && <p>No single step gives back an hour or more.</p>}
      {r.steps.length > 4 && <button onClick={() => setAll(!all)}>{all ? "Show fewer steps" : `Show all ${r.steps.length} steps`}</button>}
    </section>
  );
}
