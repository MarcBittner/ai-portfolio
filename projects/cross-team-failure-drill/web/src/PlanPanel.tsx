import { useEffect, useRef, useState } from "react";
import type { Design } from "./design";
import type { Review, RuleId } from "./rules";
import { secs } from "./rules";
import { drillName, EFFORT, sentence, type Advice, type Plan } from "./solve";

interface Note { source: "model" | "rules"; label: string; why: string; opening: string; teams: { team: string; reason: string; changes: { call: string; what: string[] }[] }[] }

export function worstResult(r: Review) {
  return [...r.results].sort((a, b) => b.findings.length - a.findings.length || b.out.dur - a.out.dur)[0];
}

const FIRST: RuleId[] = ["answer", "repeat", "cost", "capacity", "normal", "blip", "promise"];
/** What a reader should hear first about a failed drill. */
export const headline = (r: Review, n: number) =>
  [...worstResult(r).findings].sort((a, b) => FIRST.indexOf(a.rule) - FIRST.indexOf(b.rule)).slice(0, n).map((f) => f.text).join(" ");

function facts(design: Design, review: Review, plan: Plan) {
  const w = worstResult(review), first = sentence(w.drill, headline(review, 2));
  const callers = [...new Set(design.services.filter((s) => s.calls.length).map((s) => s.team))];
  return {
    journey: design.journey.name, promise: secs(design.journey.promise_ms),
    worst_now: first[0].toUpperCase() + first.slice(1), worst_after: secs(plan.worst),
    changes: plan.changes.map(({ team, service, to, what, without }) => ({ team, service, to, what, without })),
    not_asked: callers.filter((t) => !plan.teams.includes(t)),
  };
}

export const noteText = (n: Note) =>
  [n.opening, ...n.teams.map((t) => `${t.team}\n${t.reason}\n${t.changes.map((c) => `- ${c.call}: ${c.what.join(", ")}`).join("\n")}`)].join("\n\n");

function NoteBox({ design, review, plan }: { design: Design; review: Review; plan: Plan }) {
  const [note, setNote] = useState<Note | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState(""), [copied, setCopied] = useState("");
  const asked = useRef(0);
  useEffect(() => { asked.current++; setNote(null); setError(""); setBusy(false); }, [plan]);

  async function draft() {
    const mine = ++asked.current;
    setBusy(true); setError(""); setNote(null); setCopied("");
    try {
      const r = await fetch("/api/note", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(facts(design, review, plan)), signal: AbortSignal.timeout(30_000) });
      if (!r.ok) throw new Error(String(r.status));
      const n = (await r.json()) as Note;
      if (mine === asked.current) setNote(n);
    } catch {
      if (mine === asked.current) setError("The note could not be written. Your design is safe in this browser. Press the button again.");
    }
    if (mine === asked.current) setBusy(false);
  }
  async function copy() {
    try { await navigator.clipboard.writeText(noteText(note!)); setCopied("Copied"); } catch { setCopied("Select the text to copy it"); }
  }
  return (
    <div className="note">
      <button onClick={draft} disabled={busy}>{busy ? "Writing the note" : "Draft the note to the teams"}</button>
      {error && <p className="no" role="alert">{error}</p>}
      {note && (
        <article aria-live="polite">
          <p className={`source ${note.source}`}><b>{note.source === "model" ? `Written by a model: ${note.label}` : note.label}</b> {note.why}</p>
          <p>{note.opening}</p>
          {note.teams.map((t) => <section key={t.team}><h4>{t.team}</h4><p>{t.reason}</p><ul>{t.changes.map((c) => <li key={c.call}><b>{c.call}</b>: {c.what.join(", ")}</li>)}</ul></section>)}
          <button className="quiet" onClick={copy}>Copy the note</button> <small>{copied}</small>
        </article>
      )}
    </div>
  );
}

function Changes({ plan }: { plan: Plan }) {
  return (
    <ol className="changes">
      {plan.changes.map((c) => (
        <li key={c.service + c.to}>
          <small>{c.team}</small>
          <b>{c.service} to {c.to}</b>
          <ul>{c.what.map((w) => <li key={w}>{w}</li>)}</ul>
          <p>Without it, {c.without}</p>
        </li>
      ))}
    </ol>
  );
}

export function PlanPanel({ design, review, advice, frozen, onKeep }: { design: Design; review: Review; advice: Advice | null; frozen: string[]; onKeep: (d: Design) => void }) {
  if (!advice) return <section className="panel plan"><h2>Smallest plan</h2><p>Searching the settings.</p></section>;
  const { plan, nearest, stuck, complete } = advice, show = plan ?? nearest;
  if (plan && !plan.changes.length) return <section className="panel plan"><h2>Nothing to change</h2><p className="yes">✓ All {review.results.length} drills pass with these settings. The longest wait is {secs(plan.worst)}.</p><p>Change a setting below to see what it breaks.</p></section>;
  return (
    <section className="panel plan">
      <h2>{plan ? "Smallest plan that passes every drill" : nearest ? "No plan keeps this promise" : complete ? frozen.length ? "No plan with these teams" : "No plan passes every drill" : "Too many combinations"}</h2>
      {frozen.length > 0 && <p><small>Left out: {frozen.join(", ")}</small></p>}
      {plan && <p><b>{plan.changes.length} {plan.changes.length === 1 ? "change" : "changes"}, {plan.teams.length} {plan.teams.length === 1 ? "team" : "teams"}, effort {plan.effort}.</b> Longest wait {secs(plan.worst)}.</p>}
      {!plan && nearest && <p>The shortest promise that can be kept is <b>{secs(nearest.design.journey.promise_ms)}</b>, with {nearest.changes.length ? "these changes" : "no changes"} (effort {nearest.effort}).</p>}
      {!show && complete && (stuck.length
        ? <><p>Nobody who is free to change can fix:</p><ul>{stuck.map((d) => <li key={d.leaf + d.mode}>{drillName(d.leaf, d.mode)}</li>)}</ul><p>{frozen.length ? "Free another team, or agree" : "Agree"} on a fallback for a call on the way there and add it to the design.</p></>
        : <p>Each drill can be fixed alone, but not all of them together. Relax the cost limit or the peak{frozen.length ? ", or free another team" : ""}.</p>)}
      {!complete && <p className="no">The search stopped early, so {show ? "a smaller plan may exist" : "a plan may exist that it did not reach"}. Leave out a team or split the journey.</p>}
      {show && <Changes plan={show} />}
      {show && <button className="main" onClick={() => onKeep(show.design)}>{plan ? "Keep these settings" : "Accept this promise"}</button>}
      {plan && <NoteBox design={design} review={review} plan={plan} />}
      <p><small>Effort: {EFFORT.setting} for a timeout or tries, {EFFORT.key} for a request key, {EFFORT.fallback} for a fallback, and {EFFORT.team} for each team that has to be asked.</small></p>
    </section>
  );
}
