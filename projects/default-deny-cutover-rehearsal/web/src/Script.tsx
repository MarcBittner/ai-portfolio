import { useState } from "react";
import type { Script, Wave } from "./types";
import { asText, scriptWarning } from "./view";

function Block({ title, lines }: { title: string; lines: string[] }) {
  const [said, setSaid] = useState("");
  const copy = () => navigator.clipboard.writeText(asText(lines)).then(() => setSaid("Copied"), () => setSaid("Select the text to copy it"));
  return (
    <div className="block">
      <div className="row"><h4>{title}</h4><button className="small" disabled={!lines.length} onClick={copy}>Copy</button><span role="status">{said}</span></div>
      <pre tabIndex={0}>{lines.length ? lines.join("\n") : "Nothing to do on this device."}</pre>
    </div>
  );
}

export function ScriptView({ script, wave }: { script: Script; wave: Wave }) {
  return (
    <section id="script" aria-label="Change script">
      <h2>Change script for wave {script.wave}</h2>
      {scriptWarning(wave) && <p className="error">{scriptWarning(wave)}</p>}
      <p>New rules go in first, the old broad permits come out last. The way back puts the broad permits in again first. Any device may go first.</p>
      {!script.parts.length && <p>This wave changes nothing.</p>}
      {script.parts.map((p) => (
        <article key={p.device}>
          <h3>{p.device} <small>{p.kind}</small></h3>
          <div className="two"><Block title="Cut over" lines={p.forward} /><Block title="Go back" lines={p.back} /></div>
          {p.notes.map((n) => <p key={n} className="note">{n}</p>)}
        </article>
      ))}
    </section>
  );
}
