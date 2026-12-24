"use client";
import { useState } from "react";
import { save, text } from "./api";

export default function Own({ now, error, busy, onUse, onClose }: { now: string | null; error: string; busy: boolean; onUse: (csv: string) => void; onClose: () => void }) {
  const [csv, setCsv] = useState(now ?? "");
  const [note, setNote] = useState("");
  const example = (use: (t: string) => void) => text("/api/example").then(use, (e: Error) => setNote(e.message));
  return (
    <section className="own" aria-label="Use your own scores">
      <h2>Use your own scores</h2>
      <p>One row for each session and skill, as CSV. Leave v3, v4 or human empty where there is no score. Use IDs, not names. The server works on the table and keeps no copy. Your browser keeps it until you press “Reset sample data”.</p>
      <textarea aria-label="Scores as CSV" rows={9} value={csv} spellCheck={false} placeholder="session,week,customer,person,work,skill,v3,v4,human,transcript_kept" onChange={(e) => setCsv(e.target.value)} />
      <div className="actions">
        <button disabled={busy || !csv.trim()} onClick={() => onUse(csv)}>Check these scores</button>
        <button className="quiet" onClick={() => example(setCsv)}>Fill in an example</button>
        <button className="quiet" onClick={() => example((t) => save(t, "scores-example.csv"))}>Download the example</button>
        <label className="file quiet">Open a CSV file<input type="file" accept=".csv,text/csv" onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (!file) return;
          if (file.size > 1_000_000) setNote("That file is over 1 MB. Use fewer weeks.");
          else file.text().then((t) => { setCsv(t); setNote(""); });
        }} /></label>
        <button className="link" onClick={onClose}>Close</button>
      </div>
      {(error || note) && <p className="error" role="alert">{error || note}</p>}
    </section>
  );
}
