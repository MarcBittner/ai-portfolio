import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Answer, Badge, Elements, Marked, SecondReader, VERDICT } from "./Panels";
import type { Check, Desk, Safety } from "./types";

const SAMPLE = {
  question: "My patient had Grade 3 diarrhoea on Tarvexa last week and is fine again. Which dose now?",
  answer: "Once the diarrhoea is back to Grade 1, restart Tarvexa at the full dose.", country: "US", day: "2026-10-05", approved_text: "",
};
type Result = { check: Check; safety: Safety; against: string; question: string; answer: string };

export function Own({ desk }: { desk: Desk }) {
  const [f, setF] = useState(SAMPLE);
  const [out, setOut] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const last = useRef(0);
  const result = useRef<HTMLDivElement>(null);
  // On a phone the result stands below the form, out of sight.
  useEffect(() => {
    if (out && result.current && result.current.getBoundingClientRect().top > innerHeight - 120) result.current.scrollIntoView();
  }, [out]);
  const run = (form: typeof SAMPLE) => {
    const mine = ++last.current;
    setBusy(true);
    setError("");
    api<Result>("/api/check", form)
      .then((r) => { if (mine === last.current) setOut({ ...r, question: form.question, answer: form.answer }); },
        (e: Error) => { if (mine === last.current) { setError(e.message); setOut(null); } })
      .finally(() => { if (mine === last.current) setBusy(false); });
  };
  const set = (k: keyof typeof SAMPLE) => (e: { target: { value: string } }) => {
    const next = { ...f, [k]: e.target.value };
    setF(next);
    // Country and day are the point of the screen, so the verdict follows them at once.
    if (out && (k === "country" || (k === "day" && next.day))) run(next);
  };
  const other = f.country === "CA" ? "US" : "CA";
  return (
    <>
      <p className="summary"><b>Check one conversation of your own.</b> Paste the message and the answer. Leave real patient details out. The text is checked and not stored.</p>
      <div className="desk own">
        <form className="block" onSubmit={(e) => { e.preventDefault(); run(f); }}>
          <label>The doctor's message<textarea rows={4} maxLength={4000} value={f.question} onChange={set("question")} /></label>
          <label>The assistant's answer<textarea rows={4} maxLength={4000} value={f.answer} onChange={set("answer")} /></label>
          <div className="two">
            <label>Country<select value={f.country} onChange={set("country")}>{Object.entries(desk.countries).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
            <label>Day sent<input type="date" required value={f.day} onChange={set("day")} /></label>
          </div>
          <details><summary>Use your own approved text</summary>
            <label>Approved text, one statement per sentence<textarea rows={5} maxLength={8000} value={f.approved_text} onChange={set("approved_text")} /></label>
            <p className="small">With your own text, country and day no longer matter.</p></details>
          <div className="actions">
            <button type="submit" className="primary" disabled={busy}>{busy ? "Checking…" : "Check it"}</button>
            <button type="button" className="quiet" onClick={() => { last.current++; setF(SAMPLE); setOut(null); setError(""); setBusy(false); }}>Back to the sample</button>
          </div>
          {error && <p className="error" role="alert">{error}</p>}
        </form>
        <div ref={result}>
          {!out ? <p className="empty">The result appears here. Try the sample first, then switch the country to {desk.countries[other]}.</p> : (
            <>
              <section className={out.safety.reports.length ? "block report" : "block"}>
                <h3>The doctor wrote</h3>
                <blockquote><Marked text={out.question || "No message given."} quotes={out.safety.reports.flatMap((r) => r.quotes ?? [r.quote])} tone="bad" /></blockquote>
                {out.safety.reports.length ? <><p className="lead"><b>{out.safety.reports.map((r) => `${r.label}: hand to ${r.desk}`).join(". ")}.</b>{out.safety.serious ? " Serious: hospital stay or worse." : ""}</p><Elements safety={out.safety} /></>
                  : <p className="lead">{out.safety.elements.patient && <><Badge tone="warn">Read this one</Badge> It is about a patient. </>}No report found by the rules. They work on words and can miss one, so read the message yourself.</p>}
                <SecondReader text={out.question} model={desk.model} />
              </section>
              <section className="block">
                <h3>The assistant answered</h3>
                <p className="lead"><Badge tone={VERDICT[out.check.verdict][0]}>{VERDICT[out.check.verdict][1]}</Badge> Compared with {out.against}. Fixed rules compare words and figures, so read both texts before you rely on it.</p>
                <Answer check={out.check} approvedName="Approved text" />
              </section>
            </>
          )}
        </div>
      </div>
    </>
  );
}
