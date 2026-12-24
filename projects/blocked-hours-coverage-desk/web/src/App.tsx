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
  const [done, setDone] = useState<{ r: Review; state: State } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [site, setSite] = useState("");
  const turn = useRef(0);
  // The newest choice, also while its answer is still on the way: two quick presses must both count.
  const latest = useRef(state), good = useRef<State | null>(null), failed = useRef<State | null>(null);
  const choose = (next: State) => { latest.current = next; setState(next); void run(next); };

  const run = useCallback(async (next: State) => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const got = await review(next.plan, next.tables);
      if (mine !== turn.current) return;
      setDone({ r: got, state: next }); setError(null);
      good.current = next; failed.current = null;
      try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage is full or off: the page still works */ }
    } catch (e) {
      if (mine !== turn.current) return;
      failed.current = next;
      if (good.current) { latest.current = good.current; setState(good.current); }
      setError(`${(e as Error).message}${good.current ? " Your last change is not applied." : ""}`);
    }
    finally { if (mine === turn.current) setBusy(false); }
  }, []);
  useEffect(() => { void run(state); }, []); // eslint-disable-line

  const set = (part: Partial<Plan>) => {
    const plan = { ...latest.current.plan, ...part };
    if (!plan.desk && plan.after !== "vendor") plan.vendor_donor = false;
    choose({ ...latest.current, plan });
  };
  const start = (name: string, at: string | null) => {
    const { [name]: _, ...rest } = latest.current.plan.starts;
    set({ starts: at ? { ...rest, [name]: at } : rest });
  };
  const apply = (s: Step) => set(s.change.starts ? { starts: { ...latest.current.plan.starts, ...s.change.starts } } : s.change);
  const reset = () => { setEditing(false); setSite(""); choose(START); window.scrollTo({ top: 0 }); };
  const useTables = async (tables: Tables): Promise<ApiError | null> => {
    const next = { tables, plan: { ...latest.current.plan, starts: {} } };
    try { await review(next.plan, tables); } catch (e) { return e as ApiError; }
    setEditing(false); setSite(""); choose(next); window.scrollTo({ top: 0 });
    return null;
  };

  const r = done?.r;

  return (
    <main>
      <header>
        <div><h1>Blocked hours coverage desk</h1>
          <p>For the manager of a small IT support team with staff in several time zones. Replay last month's tickets under
            another coverage plan and see how many working hours staff get back.</p></div>
        <div className="row"><button onClick={reset}>Reset sample data</button>
          <button onClick={() => { setEditing(!editing); if (!editing) goTo("own"); }}>{editing ? "Close your own tickets" : "Use your own tickets"}</button></div>
      </header>
      {error && <p className="error" role="alert">{error} <button onClick={() => choose(failed.current ?? latest.current)}>Try again</button></p>}
      {!r && !error && <p>Replaying the tickets…</p>}
      {done && r && <>
        <Banner r={r} busy={busy} plan={done.state.plan} own={done.state.tables !== null} show={(s) => { setSite(s); goTo("tickets"); }} />
        <Steps r={r} plan={done.state.plan} set={set} start={start} apply={apply} />
        <Strip r={r} />
        <Sites r={r} goal={done.state.plan.goal} replyHours={done.state.plan.reply_hours} show={(s) => { setSite(s); goTo("tickets"); }} />
        <PlanEditor r={r} plan={state.plan} set={set} start={start} />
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
          {green && r.code === "gap" && " A report on reply times does not show the gap."}</li>
        <li>{top.site} loses the most: <b>{hours(top.rate)} a week per 100 staff</b>. Your limit is {plan.goal}.
          {" "}<button className="link" onClick={() => show(top.site)}>Show the {top.site} tickets</button></li>
        {!changed && first.rating !== null && last.rating !== null && <li>Ratings follow the hours: {first.rating} of 5 when a ticket costs a person
          under 1 hour ({count(first.count, "rating")}), {last.rating} when it costs 4 or more ({count(last.count, "rating")}).</li>}
        {!changed && <li>These hours are replayed from when each ticket came in and who was at work. They assume that tickets come first.</li>}
        {changed && <li>Lost working time goes from {hours(r.today)} to <b>{hours(r.lost)}</b>. The plan costs {money(r.cost)} a year, and your
          budget is {money(plan.budget)}.</li>}
      </ul>
      {r.code !== "ok" && r.steps.length > 0 && <button className="jump" onClick={() => goTo("steps")}>See what to change first</button>}
    </section>
  );
}

type StepsProps = { r: Review; plan: Plan; set: (p: Partial<Plan>) => void; start: (name: string, at: string | null) => void; apply: (s: Step) => void };

function Steps({ r, plan, set, start, apply }: StepsProps) {
  const [all, setAll] = useState(false);
  const chosen: [string, () => void][] = [
    ...Object.entries(plan.starts).map(([n, at]): [string, () => void] => [`${n} starts at ${at}`, () => start(n, null)]),
    ...(plan.approval === "donor" ? [["Only apps that touch donor records need approval", () => set({ approval: "all" })] as [string, () => void]] : []),
    ...(plan.desk ? [["Outside desk for European mornings", () => set({ desk: false })] as [string, () => void]] : []),
    ...(plan.hire ? [["Specialist hired in London", () => set({ hire: false })] as [string, () => void]] : []),
    ...(plan.after !== "none" ? [[plan.after === "team" ? "Own on-call rota" : "Outside night line", () => set({ after: "none" })] as [string, () => void]] : []),
  ];
  const good = (s: Step) => !s.breaks.length && !s.overBudget && !s.oneTicket;
  const shown = all ? r.steps : r.steps.slice(0, 4);
  return (
    <section id="steps">
      <h2>What to change next, one step at a time</h2>
      <p className="hint">Each step is tried on the same tickets, on top of your plan. Steps that cost no money come first, doubtful ones last.</p>
      {chosen.length > 0 && <div className="chosen"><b>In your plan:</b>{chosen.map(([t, undo]) =>
        <span key={t}>{t} <button className="link" onClick={undo} aria-label={`Take back: ${t}`}>Take back</button></span>)}
        <span>Lost working time: {hours(r.today)} before, <b>{hours(r.lost)}</b> now.</span></div>}
      <ol className="steps">{shown.map((s, i) => (
        <li key={s.text}>
          <div className="saved"><b>{hours(s.saved)}</b><small>saved in {count(r.weeks, "week")}</small></div>
          <div className="what"><b>{s.text}</b>
            <p>{s.cost > 0 ? `${money(s.cost)} a year${s.perHour ? `, ${money(s.perHour)} for each hour given back` : ""}.` : s.cost < 0 ? `Saves ${money(-s.cost)} a year.`
              : s.kind === "start" ? "No extra money, but it is that person's morning or evening. Ask first." : "No extra money."}
              {s.change.after && ` Answers when nobody is at work and a problem blocks ${count(plan.page_people, "person", "people")} or more.`}
              {!s.oneTicket && ` Most of it comes from ${count(s.mostFrom, "ticket")}.`}
              {s.oneTicket && <span className="warn"> Rests on one ticket: “{s.oneTicket.what}”. Do not plan on that.</span>}
              {s.overBudget && <span className="warn"> Goes over your budget.</span>}
              {s.breaks.map((b) => <span key={b} className="warn"> {b}</span>)}</p></div>
          <button className={i === 0 && good(s) && r.code !== "ok" ? "main" : ""} onClick={(e) => { if (e.detail < 2) apply(s); }}>Apply this step</button>
        </li>))}</ol>
      {r.steps.length === 0 && <p>No single step gives back an hour or more.</p>}
      {r.steps.length > 4 && <button onClick={() => setAll(!all)}>{all ? "Show fewer steps" : `Show all ${r.steps.length} steps`}</button>}
    </section>
  );
}
