import { useState } from "react";
import type { View } from "../lib/types";

export function Notes({ view }: { view: View }) {
  const [copied, setCopied] = useState("");
  const copy = async (team: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(team);
    } catch {
      setCopied(`not ${team}`);
    }
  };
  return (
    <section>
      <h2>What each team has to do</h2>
      <p>Written from the records as they are now. It changes with each repair and decision.</p>
      <div className="notes">
        {view.notes.map((n) => (
          <article key={n.team}>
            <h3>{n.team} <span className="small">{n.count} open</span></h3>
            <pre>{n.text}</pre>
            <button onClick={() => copy(n.team, n.text)}>
              {copied === n.team ? "Copied" : copied === `not ${n.team}` ? "This browser blocks copying. Select the text." : `Copy the note for ${n.team}`}
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}
