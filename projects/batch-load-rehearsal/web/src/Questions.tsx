import { useState } from "react";
import type { Finding } from "./types";

export function Questions({ findings, locked, canLoad, onAnswer }: { findings: Finding[]; locked: boolean; canLoad: boolean; onAnswer: (id: string, value: string | null) => void }) {
  const [copied, setCopied] = useState("");
  const open = findings.filter((f) => !f.chosen).length;
  async function copy() {
    const text = findings.map((f) => `To ${f.owner}: ${f.ask}`).join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied.");
    } catch {
      setCopied("This browser does not allow copying. Select the text instead.");
    }
  }
  return (
    <section id="questions">
      <h2>2. Questions about tonight's files {open > 0 && <span className="count">{open} open</span>}</h2>
      {findings.length === 0 ? <p>The files match what each source agreed to send. Nothing to decide.</p> : (
        <>
          <p>The rows a question touches stay out until you decide. Nothing is guessed.</p>
          <div className="cards">
            {findings.map((f) => (
              <article key={f.id} className={f.chosen ? "settled" : ""}>
                <h3>{f.title}</h3>
                {f.evidence.map((e) => <p key={e}>{e}</p>)}
                <div className="options" role="group" aria-label={f.title}>
                  {f.options.map((o) => (
                    <button key={o.value} disabled={locked} aria-pressed={f.chosen === o.value} onClick={() => onAnswer(f.id, f.chosen === o.value ? null : o.value)}>
                      <b>{f.chosen === o.value ? "✓ " : ""}{o.label}</b><small>{o.why}</small>
                    </button>))}
                </div>
                <p className="ask"><small>To {f.owner}:</small> {f.ask}</p>
              </article>))}
          </div>
          <p className="row"><button onClick={copy}>Copy the messages to the source owners</button> <span role="status">{copied}</span></p>
          {canLoad && !locked && <p><b>Nothing is open.</b> <button onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}>Go to the load button</button></p>}
        </>)}
    </section>
  );
}
