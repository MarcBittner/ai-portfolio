import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import { Chip } from "./Parts";
import type { ReadResult, Setup, State } from "./types";
import { intoView } from "./view";

export default function Mail({ state, setup }: { state: State; setup: Setup }) {
  const [mail, setMail] = useState({ ...setup.samples[0] });
  const [result, setResult] = useState<ReadResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);
  const answer = useRef<HTMLElement>(null);
  useEffect(() => { if (result) intoView(answer.current); }, [result]);
  const edit = (m: Partial<typeof mail>) => { turn.current++; setBusy(false); setMail({ ...mail, ...m }); setResult(null); setError(""); };
  const read = async () => {
    const mine = ++turn.current;
    setBusy(true); setError("");
    try {
      const r = await call<ReadResult>("read", { ...state, sender: mail.sender, received: mail.received, body: mail.body });
      if (mine === turn.current) setResult(r);
    } catch (e) {
      if (mine === turn.current) { setResult(null); setError((e as Error).message); }
    }
    if (mine === turn.current) setBusy(false);
  };
  const left = result?.rows.filter((r) => r.state !== "alone").length ?? 0;
  return (
    <main className="two wide">
      <section>
        <h2>Try a mail</h2>
        <p>Run one order through the plan as it stands now, with your house rules. Change the text or paste your own. It is not stored
          {setup.model_connected ? ". If a step needs the model, the mail goes to it." : "."}</p>
        <div className="pick" role="group" aria-label="Examples">
          {setup.samples.map((s) => <button key={s.label} aria-pressed={mail.label === s.label} onClick={() => edit(s)}>{s.label}</button>)}
        </div>
        <label className="line">From<input value={mail.sender} onChange={(e) => edit({ sender: e.target.value })} /></label>
        <label className="line">Received<input type="date" value={mail.received} onChange={(e) => edit({ received: e.target.value })} /></label>
        <label className="line">Mail<textarea rows={11} value={mail.body} onChange={(e) => edit({ body: e.target.value })} /></label>
        <button className="main" onClick={read} disabled={busy}>{busy ? "Reading" : "Read this mail"}</button>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      <section aria-live="polite" ref={answer}>
        <h2>What would be entered</h2>
        {!result ? <p>Press <b>Read this mail</b>. Each step shows its answer, who gave it, and if a clerk has to look.</p> : (
          <>
            <p className={`source ${result.model_used ? "" : "off"}`}>
              {result.model_used ? "The connected model read this mail. It is not the model that was measured, so a clerk confirms what it says."
                : result.model_wanted ? `${result.note} A plain lookup, text rule or word match stands in, and a clerk confirms it.`
                  : "No step of this mail needed the model."}
            </p>
            <div className="reads">
              {result.rows.map((r) => (
                <div key={r.id} className="read">
                  <span>{r.name}</span><b>{r.value || "left open"}</b><Chip mode={r.state} />
                  <small>{r.value ? `${r.who}: ${r.why}` : `No answer: ${r.why}`}</small>
                </div>
              ))}
            </div>
            <p>{left ? `The clerk looks at ${left} of 5 fields.` : "The clerk does not have to open this order."}</p>
          </>
        )}
      </section>
    </main>
  );
}
