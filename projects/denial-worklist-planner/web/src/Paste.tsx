import { useEffect, useState } from "react";

import { get, post } from "./api";
import type { Checked } from "./types";
import { clock, exact, money, percent } from "./view";

export default function PasteCheck({ hours, rateCents }: { hours: number; rateCents: number }) {
  const [text, setText] = useState("");
  const [result, setResult] = useState<Checked | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    get<{ example_claim: unknown }>("/api/reference")
      .then((reference) => setText(JSON.stringify(reference.example_claim, null, 2)))
      .catch(() => setNote("The example claim could not be read."));
  }, []);

  const check = async () => {
    setBusy(true);
    setNote("");
    setResult(null);
    let body: unknown;
    try {
      body = JSON.parse(text);
    } catch (error) {
      setNote(`That is not valid JSON: ${error instanceof Error ? error.message : "unreadable"}`);
      setBusy(false);
      return;
    }
    try {
      setResult(await post<Checked>(
        `/api/check?hours=${hours}&rate_cents=${rateCents}`, body,
      ));
    } catch (error) {
      setNote(error instanceof Error ? error.message : "That claim could not be checked.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card" aria-label="Check a claim of your own">
      <h2>Check a claim of your own</h2>
      <p className="hint">
        Paste one denied claim as JSON. It is scrubbed and priced against the same rules as the
        board, then placed in today&apos;s order. Nothing you paste is stored.
      </p>
      <textarea
        value={text} onChange={(event) => setText(event.target.value)} rows={14} spellCheck={false}
        aria-label="One denied claim as JSON"
      />
      <div className="row">
        <button onClick={check} disabled={busy || !text.trim()}>Check this claim</button>
        <button className="ghost" onClick={() => { setResult(null); setNote(""); }} disabled={busy}>
          Clear the result
        </button>
      </div>
      {note && <p className="note" role="alert">{note}</p>}
      {result && (
        <div className="result">
          <h3>
            <code>{result.reason_key.replace("|", " ")}</code> {result.reason}
          </h3>
          <p>
            {result.score.bucket_reason}. {result.fix_label} at {clock(result.score.minutes)},
            {" "}overturned {result.score.appeals_overturned} of {result.score.appeals_worked} times
            {" "}({percent(result.score.overturn_rate)}), worth {exact(result.score.expected_cents)}
            {" "}or {money(result.score.yield_cents_per_hour)} per biller hour.
          </p>
          <p>
            {result.rank > 0
              ? `It would sit at place ${result.rank} of ${result.of} on today's list.`
              : "It would not be on today's list at all."}
          </p>
          <ul className="findings">
            {result.findings.map((finding) => (
              <li key={finding.code + finding.field} className={`finding-${finding.severity}`}>
                <code>{finding.code}</code> {finding.message}
              </li>
            ))}
            {result.findings.length === 0 && <li>The claim passes every edit.</li>}
          </ul>
        </div>
      )}
    </section>
  );
}
