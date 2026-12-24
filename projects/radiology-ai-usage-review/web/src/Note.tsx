import { useEffect, useMemo, useRef, useState } from "react";
import type { Analysis } from "./core/analyse";
import type { Sooner } from "./core/claims";
import { check, template } from "./core/note";
import type { Account } from "./App";
import type { Plan } from "./core/plan";
import type { Settings } from "./core/types";
import { buildFacts } from "./view";

const RULES = "Plain template, no language model";

/** A little longer than the server waits for the model. */
const PATIENCE = 50_000;

interface Props {
  a: Analysis;
  plan: Plan;
  settings: Settings;
  sooner: Sooner;
  draft: Account["draft"];
  onDraft: (draft: Account["draft"]) => void;
}

export function Note({ a, plan, settings, sooner, draft, onDraft }: Props) {
  const facts = useMemo(() => buildFacts(a, plan, settings, sooner), [a, plan, settings, sooner]);
  const key = JSON.stringify(facts), kept = draft?.facts === key ? draft : null;
  const [text, setText] = useState(() => kept?.text ?? template(facts));
  const [source, setSource] = useState(kept?.source ?? RULES);
  const [reason, setReason] = useState(kept?.reason ?? "");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");
  const asked = useRef<AbortController | null>(null);
  useEffect(() => () => asked.current?.abort("left"), []);

  if (plan.verdict === "no_data") return <p>There are too few studies in this log to write about. Export at least four weeks.</p>;
  if (plan.verdict === "past") return <p>The review date has passed. Set the next one under "What to fix first", then come back for the note.</p>;
  const problems = check(text, facts);

  const fallBack = (why: string) => { setText(template(facts)); setSource(RULES); setReason(why); onDraft(null); };
  const write = async () => {
    const stop = (asked.current = new AbortController());
    const late = setTimeout(() => stop.abort("late"), PATIENCE);
    setBusy(true); setReason(""); setCopied("");
    try {
      const r = await fetch("/api/note", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(facts), signal: stop.signal });
      if (!r.ok) return fallBack("The server refused the request, so this is the plain template.");
      const d = (await r.json()) as { text: string | null; source: string | null; reason: string | null };
      if (!d.text) return fallBack(`${d.reason}, so this is the plain template.`);
      const wrong = check(d.text, facts);
      if (wrong.length) return fallBack(`A language model wrote a draft and the check refused it: ${wrong[0]}. This is the plain template.`);
      const made = { text: d.text, source: `Written by ${d.source}`, reason: "It passed the check below before it was shown." };
      setText(made.text); setSource(made.source); setReason(made.reason); onDraft({ facts: key, ...made });
    } catch {
      if (stop.signal.reason !== "left") fallBack("The server did not answer, so this is the plain template.");
    } finally {
      clearTimeout(late);
      if (stop.signal.reason !== "left") setBusy(false);
    }
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied("Copied."); } catch { setCopied("The browser refused to copy. Select the text instead."); }
  };

  return (
    <>
      <h2>Note to the radiology lead and PACS manager</h2>
      <p className="lead">Change any word. The check runs as you type. Nothing is sent from here.</p>
      <p className="source"><b>{source}</b>{reason && ` ${reason}`}</p>
      <label className="sr" htmlFor="note">Note text</label>
      <textarea id="note" rows={18} maxLength={5000} disabled={busy} value={text} onChange={(e) => { setText(e.target.value); setCopied(""); onDraft({ facts: key, text: e.target.value, source, reason }); }} />
      <div className="row">
        <button onClick={write} disabled={busy}>{busy ? "Writing, up to 40 seconds" : "Write it with the language model"}</button>
        <button className="quiet" onClick={() => { fallBack(""); setCopied(""); }} disabled={busy}>Back to the template</button>
        <button className="quiet" onClick={copy} disabled={busy || problems.length > 0}>Copy the note</button>
        <span role="status" className="hint">{copied}</span>
      </div>
      <div className={`verdict ${problems.length ? "bad" : "good"}`} role="status">
        <h3>{problems.length ? `Do not send yet: ${problems.length} to fix` : "The check found nothing to stop this note"}</h3>
        {!problems.length && <p>Its figures and dates are in the log or the plan. It looks for claims of accuracy, speed or a promise by their usual words, so read the note once yourself.</p>}
        {problems.length > 0 && <ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
      </div>
    </>
  );
}
