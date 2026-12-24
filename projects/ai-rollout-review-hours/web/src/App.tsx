import { useCallback, useEffect, useRef, useState } from "react";
import { Refused, review, suggest, writeNote } from "./api";
import { Calls } from "./Calls";
import { Detail } from "./Detail";
import { Hours } from "./Hours";
import { OwnData, RulesForm } from "./Settings";
import type { Decision, Note, Plan, Review } from "./types";
import { byUrgency, decisionsToSend, emptyPlan, missingReason } from "./view";

const KEY = "ai-rollout-review-hours";

function stored(): Plan {
  try {
    const p = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return p && p.rules && Array.isArray(p.loans) && p.decisions && p.scopes ? p : emptyPlan();
  } catch {
    return emptyPlan();
  }
}

function keep(p: Plan) {
  try { localStorage.setItem(KEY, JSON.stringify(p)); } catch { /* A full or blocked store only costs the reload. */ }
}

export default function App() {
  const [plan, setPlan] = useState<Plan>(stored);
  const [result, setResult] = useState<Review | null>(null);
  const [selected, setSelected] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [drafting, setDrafting] = useState(false);
  const [note, setNote] = useState<Note | null>(null);
  const [copied, setCopied] = useState("");
  const turn = useRef(0);
  const detail = useRef<HTMLDivElement>(null);
  const time = useRef<HTMLDivElement>(null);
  const alert = useRef<HTMLDivElement>(null);

  // The button that was refused can be far down the page, above all on a phone.
  useEffect(() => { if (errors.length) alert.current?.scrollIntoView({ behavior: "smooth", block: "center" }); }, [errors]);

  /** A change only takes hold when the server accepts it, so a refused loan leaves the plan as it was. */
  const apply = useCallback(async (next: Plan, ask = review): Promise<boolean> => {
    const mine = ++turn.current;
    setBusy(true);
    setErrors([]);
    try {
      const r = await ask(next);
      if (mine !== turn.current) return false;
      const settled = { ...next, loans: r.loans };
      setPlan(settled);
      setResult(r);
      setNote(null);
      keep(settled);
      setSelected((s) => (r.teams.some((t) => t.team === s) ? s : byUrgency(r.teams)[0]?.team ?? ""));
      return true;
    } catch (e) {
      if (mine === turn.current) setErrors(e instanceof Refused ? e.problems : ["Something went wrong on this page"]);
      return false;
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  useEffect(() => { void apply(stored()); }, [apply]);

  const decide = (team: string, d: Decision) => {
    const next = { ...plan, decisions: { ...plan.decisions, [team]: d } };
    setPlan(next);
    keep(next);
    setNote(null);
  };

  const draft = async () => {
    setBusy(true);
    setDrafting(true);
    setErrors([]);
    setCopied("");
    const mine = ++turn.current;
    try {
      const n = await writeNote(plan, decisionsToSend(teams, plan.decisions));
      if (mine === turn.current) setNote(n);
    } catch (e) {
      if (mine === turn.current) setErrors(e instanceof Refused ? e.problems : ["Something went wrong on this page"]);
    } finally {
      setDrafting(false);
      if (mine === turn.current) setBusy(false);
    }
  };

  const reset = () => { setNote(null); setSelected(""); void apply(emptyPlan()); };

  const problems = errors.length > 0 && (
    <div className="error" role="alert" ref={alert}>
      <strong>{result ? "Not done." : "The review could not be loaded."}</strong>
      <ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul>
      {!result && <p><button onClick={() => apply(plan)}>Try again</button> <button onClick={reset}>Reset sample data</button></p>}
    </div>
  );

  if (!result) return <main>{problems || <p className="loading">Reading the changes…</p>}</main>;

  const teams = byUrgency(result.teams);
  const team = teams.find((t) => t.team === selected) ?? teams[0];
  const open = teams.filter((t) => missingReason(t, plan.decisions[t.team]));
  const { org } = result;
  const wrong = teams.find((t) => t.team === org.raw_safer_but_worse[0]);
  const go = (to: typeof detail) => requestAnimationFrame(() => to.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  const show = (name: string) => { setSelected(name); go(detail); };
  const first = wrong ?? teams[0];

  return (
    <main aria-busy={busy}>
      <header>
        <p className="kicker">For a director of software development, every two weeks. {new Date(`${result.as_of}T12:00:00`).toLocaleDateString("en-US",
          { weekday: "long", month: "long", day: "numeric", year: "numeric" })}{plan.files ? ", your files" : ", invented sample"}</p>
        <button onClick={reset}>Reset sample data</button>
        <h1>Which teams can use AI coding tools more, and who will review the code?</h1>
        <p className="lead">
          {org.growth_pct !== null && <>Merged changes per four weeks are {org.growth_pct < 0 ? "down" : "up"} {Math.abs(org.growth_pct)}% since the start of the period. </>}
          On the raw change failure rate, AI-assisted changes look safer than hand-written ones in {org.raw_safer} of {org.teams} {org.teams === 1 ? "team" : "teams"}.
          {wrong && <> <strong>In {wrong.team} that is wrong:</strong> among changes of the same risk and size they fail{" "}
            {Math.abs(wrong.compare.gap ?? 0)} points more often.</>}
        </p>
        {first && <p className="start"><strong>Start here:</strong>
          <button className="primary" onClick={() => show(first.team)}>See why {first.team} should {first.advice}</button>
          <button onClick={() => go(time)}>See who has review time to lend</button></p>}
      </header>

      {problems}
      {result.warnings.map((w) => <p className="warning" key={w}>{w}.</p>)}

      <Calls teams={teams} selected={team?.team} margin={result.rules.margin} decisions={plan.decisions} onSelect={show} />

      <div className="split">
        <div ref={detail} className="anchor">
          {team && <Detail key={team.team} team={team} review={result} decision={plan.decisions[team.team]} busy={busy}
            onDecide={(d) => decide(team.team, d)}
            onScope={(s) => apply({ ...plan, scopes: { ...plan.scopes, [team.team]: s } })} />}
        </div>
        <div ref={time} className="anchor"><Hours review={result} busy={busy}
          onLend={(loan) => apply({ ...plan, loans: [...plan.loans, loan] })}
          onReturn={(i) => apply({ ...plan, loans: plan.loans.filter((_, at) => at !== i) })}
          onSuggest={() => apply(plan, suggest)} /></div>
      </div>

      <section className="panel" aria-labelledby="note-title">
        <h2 id="note-title">Note to the CTO</h2>
        <p>Your call and its reason for each team, the loans, and what you need the CTO to agree to. Any change above clears the draft.</p>
        {open.length > 0 && <p className="warning">Write a reason for going against the advice first: {open.map((t) => t.team).join(", ")}.</p>}
        <button className="primary" onClick={draft} disabled={busy || open.length > 0}>{drafting ? "Drafting…" : "Draft the note"}</button>
        {note && (
          <div className="note">
            <p className={`source ${note.source}`}>
              {note.source === "model"
                ? `Worded by a language model (${note.label}). Code checked the calls and the numbers; read the rest before you send it.`
                : `Written by rules, not by a model. ${note.why}.`}
            </p>
            <pre>{note.text}</pre>
            <button onClick={() => navigator.clipboard.writeText(note.text).then(() => setCopied("Copied"), () => setCopied("Copy was blocked; select the text instead"))}>Copy note</button>{" "}
            <span role="status">{copied}</span>
          </div>
        )}
      </section>

      <RulesForm key={JSON.stringify(plan.rules)} rules={plan.rules} busy={busy} onApply={(rules) => apply({ ...plan, rules })} />
      <OwnData files={plan.files} busy={busy}
        onReview={(files) => { setSelected(""); return apply({ ...emptyPlan(), rules: plan.rules, files }); }} />
      <footer>All teams, people and changes in the sample are invented. Your own files are used for the answer and not stored on the server.</footer>
    </main>
  );
}
