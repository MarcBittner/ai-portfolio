import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Calendar } from "./Calendar";
import { Inputs } from "./Inputs";
import { Risk } from "./Risk";
import type { Plan, Week } from "./types";
import { moves, reopen } from "./view";

const KEY = "fix-date-week";
interface Step { week: Week; plan: Plan }

export default function App() {
  const [now, setNow] = useState<Step | null>(null);
  const [past, setPast] = useState<Step[]>([]);
  const [told, setTold] = useState<{ what: string; lines: string[] } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const result = useRef<HTMLElement>(null);

  const show = useCallback((step: Step) => {
    setNow(step);
    try { localStorage.setItem(KEY, JSON.stringify(step.week)); } catch { /* private window: the week lives in the page only */ }
  }, []);

  const go = useCallback(async (week: Week, what: string, from: Step | null, refused?: () => void) => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    try {
      const plan = await call<Plan>("/api/plan", week);
      if (mine !== turn.current) return false;
      if (from) {
        setPast((p) => [...p.slice(-19), from]);
        const lines = moves(from.plan, plan);
        setTold({ what, lines: lines.length ? lines : ["The plan stays the same."] });
      } else setTold(null);
      show({ week, plan });
      return true;
    } catch (e) {
      if (mine !== turn.current) return false;
      if (refused && e instanceof Refused) refused();
      else setError((e as Error).message);
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, [show]);

  const reset = useCallback(async () => {
    setError("");
    try {
      const week = await call<Week>("/api/sample");
      setPast([]);
      await go(week, "", null);
    } catch (e) { setError((e as Error).message); }
  }, [go]);

  /** Opens the saved week. Only a week the planner cannot read is replaced by the sample, never one it did not answer for. */
  const open = useCallback(() => {
    let saved: string | null = null;
    try { saved = localStorage.getItem(KEY); } catch { /* no storage: start from the sample */ }
    const week = reopen(saved);
    if (week) void go(week, "", null, () => void reset());
    else void reset();
  }, [go, reset]);
  useEffect(open, [open]);
  useEffect(() => { if (told) result.current?.scrollIntoView({ block: "start" }); }, [told]);

  const undo = () => {
    const last = past[past.length - 1];
    if (!last || busy) return;
    turn.current++;
    setPast(past.slice(0, -1));
    setTold(null);
    setError("");
    show(last);
  };
  const change = (week: Week, what: string) => go(week, what, now);

  return (
    <main>
      <header>
        <div>
          <p className="kicker">For the manager of a reliability team that runs other companies' systems</p>
          <h1>Which fixes go out in the next two weeks, and which dates will slip?</h1>
          <p className="lede">Each security fix has a contract date. Each fix also uses downtime from the client's error
            budget, a change window, and hours from someone with access. This page plans them all together and tests what
            to ask for when a date does not fit. All data is invented.</p>
        </div>
        <div className="tools">
          <button onClick={undo} disabled={!past.length || busy}>Undo</button>
          <button onClick={() => void reset()} disabled={busy}>Reset sample data</button>
        </div>
      </header>
      {error && <p className="error top" role="alert">{error} {now ? <button onClick={() => setError("")}>Close</button>
        : <button onClick={open}>Try again</button>}</p>}
      {!now && !error && <p>Planning the two weeks. The first visit can take a few seconds.</p>}
      {now && <>
        {Date.now() - Date.parse(now.week.start) > 2 * 86_400_000 && <p className="told">Some of these days have passed: this
          plan starts on {now.plan.days[0]}. Set a new first day on the Rules tab, or press Reset sample data.</p>}
        {told && <section className="told" ref={result} aria-live="polite"><b>{told.what}</b>
          <ul>{told.lines.map((l) => <li key={l}>{l}</li>)}</ul></section>}
        <Risk week={now.week} plan={now.plan} busy={busy} change={change} />
        <Calendar plan={now.plan} />
        <Notes plan={now.plan} />
        <Inputs week={now.week} plan={now.plan} busy={busy} change={change} />
      </>}
    </main>
  );
}

function Notes({ plan }: { plan: Plan }) {
  const [pick, setPick] = useState(plan.notes[0]?.client ?? "");
  const [copied, setCopied] = useState("");
  const note = plan.notes.find((n) => n.client === pick) ?? plan.notes[0];
  if (!note) return null;
  const copy = async () => {
    try { await navigator.clipboard.writeText(note.text); setCopied("Copied."); }
    catch { setCopied("Copying is blocked here. Select the text instead."); }
  };
  return (
    <section>
      <h2>What to tell each client</h2>
      <div className="row">
        {plan.notes.map((n) => (
          <button key={n.client} className={n.client === note.client ? "tab on" : "tab"} aria-pressed={n.client === note.client}
            onClick={() => { setPick(n.client); setCopied(""); }}>
            {n.name}{n.off_date > 0 && <span className="count" title="dates missed">{n.off_date}</span>}
          </button>))}
      </div>
      <pre className="note">{note.text}</pre>
      <div className="row"><button onClick={() => void copy()}>Copy note</button><span role="status">{copied}</span></div>
    </section>
  );
}
