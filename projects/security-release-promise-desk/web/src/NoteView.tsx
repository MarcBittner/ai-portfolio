import { useState } from "react";
import type { Change, Plan, Run } from "./model/types";
import { note } from "./model/words";

export function NoteView({ base, plan, run, changes }: { base: Plan; plan: Plan; run: Run; changes: Change[] }) {
  const text = note(plan, run, changes, base);
  const [said, setSaid] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied.");
    } catch {
      setSaid("This browser does not let the page copy. Select the text and copy it by hand.");
    }
  };
  return (
    <section>
      <h2>The Monday note</h2>
      <p>Built from the plan as it stands, with the changes you made. Nothing is sent.</p>
      <pre className="note">{text}</pre>
      <button className="main" onClick={copy}>Copy the note</button> <span role="status">{said}</span>
    </section>
  );
}
