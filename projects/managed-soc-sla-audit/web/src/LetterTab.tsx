import { useState } from "react";
import { month } from "./App";
import { call } from "./api";
import type { Letter, Review, State } from "./types";
import { claimCsv } from "./view";

export function LetterTab({ state, review, model }: { state: State; review: Review; model: boolean }) {
  const [letter, setLetter] = useState<Letter | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState("");
  const n = review.totals.contest;
  const open = state.found?.rows.filter((r) => r.proof === "claimed").length ?? 0;
  const write = async () => {
    setBusy(true);
    setError("");
    setCopied("");
    try {
      setLetter(await call<Letter>("/api/letter", month(state)));
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };
  const copy = () => navigator.clipboard.writeText(letter!.text)
    .then(() => setCopied("Copied."), () => setCopied("The browser refused. Select the text and copy it."));
  const download = () => {
    const url = URL.createObjectURL(new Blob([claimCsv(review.cases)], { type: "text/csv" }));
    Object.assign(document.createElement("a"), { href: url, download: "contested-cases.csv" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section>
      <h2>Letter to the provider</h2>
      <p>{n ? `It names the ${n} contested ${n === 1 ? "case" : "cases"} with the reason and the minutes, what is in the provider's favour, and the credit.`
        : "No case is contested, so there is nothing to write."}
        {review.totals.for_legal.length > 0 && ` The notification question on ${review.totals.for_legal.join(", ")} is left out: it goes to Legal first.`}</p>
      {open > 0 && <p className="note">{open} of their claims {open === 1 ? "is" : "are"} still open under Provider's reply. Settle
        {open === 1 ? " it" : " them"} before you send this.</p>}
      <div className="settle"><button onClick={write} disabled={busy || !n}>{busy ? "Writing..." : "Write the letter"}</button>
      <button className="quiet" onClick={download} disabled={!n}>Download the claim (CSV)</button></div>
      {!model && !letter && <p className="source">No language model is connected here, so you will get the plain letter.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {letter && <>
        <p className="source">Written by: <b>{letter.source}</b>. {letter.note}</p>
        <pre className="letter">{letter.text}</pre>
        <button className="quiet" onClick={copy}>Copy the letter</button> <span role="status">{copied}</span>
      </>}
    </section>
  );
}
