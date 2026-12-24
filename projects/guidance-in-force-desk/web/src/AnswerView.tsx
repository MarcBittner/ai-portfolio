import { useState } from "react";
import { day, highlight } from "./desk";
import type { Answer } from "./types";

export function Copy({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState("");
  return (
    <span>
      <button className="quiet" onClick={() =>
        (navigator.clipboard?.writeText(text) ?? Promise.reject()).then(() => setState("Copied"), () => setState("shown"))}>
        {label}
      </button>
      <span role="status" className="after">{state === "Copied" && "Copied"}</span>
      {state === "shown" && <textarea readOnly rows={6} value={text} aria-label="Text to copy" onFocus={(e) => e.target.select()} />}
    </span>
  );
}

const handover = (a: Answer) =>
  `Question for a policy specialist\n\n${a.question}\n\nCase: ${a.program}, action effective ${day(a.action_date)}, application received ${day(a.application_date)}\n` +
  `Why it came to you: ${a.outcome === "conflict" ? `the order of ${a.rivals.map((r) => r.source).join(" and ")} on section ${a.section} is unclear`
    : a.outcome === "rescinded" ? `section ${a.section} was rescinded for this case` : "no rule in force answers it"}`;

function Headline({ a, model }: { a: Answer; model: boolean }) {
  if (a.outcome === "answered") {
    return (
      <>
        <p className="big">{a.answer}</p>
        <p className="cite">Section {a.section} {a.title}, <strong>{a.source}</strong></p>
        <p className="by">
          {a.written_by === "model"
            ? <><b className="tag">Model answer</b> Written by {a.model_name}. Code checked that its quote is in the rule and that its figures are in the quote or your question.</>
            : <><b className="tag">Quoted rule</b> {a.model_called
                ? <>{a.model_note} You are reading the rule's own words instead.</>
                : model ? "You are reading the rule's own words, picked by search. Press Find the rule in force to have the model answer."
                : "You are reading the rule's own words, picked by search. No language model is connected to this copy."}</>}
        </p>
      </>
    );
  }
  const text = {
    "not covered": ["No answer: no rule in force covers this", "No section is close enough to the question. The desk does not guess."],
    "needs application date": ["When was the application received?",
      `Section ${a.section} ${a.title} has two wordings for this action date. Which one governs depends on when the family applied. Fill in Application received and ask again.`],
    conflict: ["No answer: two notices disagree",
      `Both change section ${a.section} for this case. One was issued later but the other starts later, or both have the same dates. A person has to say which one governs.`],
    rescinded: ["No answer: this section was rescinded", `Section ${a.section} ${a.title} has no wording in force on this case's dates.`],
  }[a.outcome];
  return (
    <>
      <p className="big none">{text[0]}</p>
      <p>{a.outcome === "not covered" && a.written_by === "model" ? "The model read the closest sections and found no rule that answers it." : text[1]}</p>
      {a.rivals.map((r) => <blockquote key={r.version_id}><b>{r.source}</b> {r.text || "Rescinds the section."}</blockquote>)}
      {a.outcome !== "needs application date" && <Copy text={handover(a)} label="Copy for a policy specialist" />}
    </>
  );
}

export function AnswerView({ a, model }: { a: Answer; model: boolean }) {
  const [before, hit, rest] = highlight(a.text, a.quote);
  return (
    <>
      <Headline a={a} model={model} />
      {a.outcome === "answered" && <blockquote>{before}<mark>{hit}</mark>{rest}</blockquote>}
      {a.plain && a.outcome !== "not covered" && (
        <div className={a.plain.state === "wrong" ? "plain wrong" : "plain"}>
          <h3>{{ wrong: "A search that ignores dates would quote the wrong text", "in force": "A search that ignores dates finds text that is in force here",
            unclear: "A search that ignores dates would pick one and not say there is another" }[a.plain.state]}</h3>
          <p>
            <b>{a.plain.source}:</b> {a.plain.text}
          </p>
          {a.plain.wordings > 1 && (
            <p className="small">The library holds {a.plain.wordings} wordings of section {a.plain.section}. Their search scores are {a.plain.gap < 0.005 ? "the same" : `within ${(Math.ceil(a.plain.gap * 100) / 100).toFixed(2)} of each other`}, so closeness cannot tell which one is in force.</p>
          )}
        </div>
      )}
      {a.trail.length > 0 && (
        <>
          <h3>Every wording of section {a.section}, and why it does or does not govern this case</h3>
          <div className="scroll trail" tabIndex={0} role="region" aria-label={`Wordings of section ${a.section}`}>
            <table>
              <thead><tr><th>Source</th><th>Applies to</th><th>Until</th><th>For this case</th></tr></thead>
              <tbody>
                {a.trail.map((t) => (
                  <tr key={t.source} className={t.state === "In force" ? "on" : ""}>
                    <th scope="row">{t.source}</th>
                    <td>{t.applies_by === "action" ? "Actions" : "Applications"} from {day(t.start)}</td>
                    <td>{t.until ? day(t.until) : "No end date"}</td>
                    <td><b>{t.state}</b></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {a.sent && (
        <details>
          <summary>{a.model_called ? "What was sent to the model" : "What a model would be sent"}</summary>
          <p className="small">
            {a.removed.length ? `Removed before sending: ${a.removed.join(", ")}. ` : "No personal data was recognized. "}
            Removal goes by patterns, so check the text for names it missed. Only wordings in force for this case are included.
          </p>
          <pre>{a.sent}</pre>
        </details>
      )}
    </>
  );
}
