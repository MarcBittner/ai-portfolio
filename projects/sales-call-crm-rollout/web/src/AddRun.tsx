import { useEffect, useState } from "react";
import { get } from "./api";
import type { Plan } from "./types";

export type Run = { csv: string; price: string };

export function AddRun({ run, result, setRun }: { run: Run | null; result: Plan["run"]; setRun: (r: Run | null) => void }) {
  const [csv, setCsv] = useState(run?.csv ?? "");
  const [price, setPrice] = useState(run?.price ?? "0.02");
  const [note, setNote] = useState("");
  useEffect(() => { if (!run) { setCsv(""); setNote(""); } }, [run]);

  const example = () => get<{ csv: string }>("/api/example-run").then((r) => { setCsv(r.csv); setNote(""); }).catch((e) => setNote(e.message));
  const add = () => {
    if (!csv.trim()) return setNote("Paste a run first, or load the example.");
    if (csv.length > 200_000) return setNote("That is too long. A run has 240 answers and fits in 200,000 characters.");
    if (price.trim() === "" || !(Number(price) >= 0 && Number(price) <= 1000)) return setNote("Give a price per call between 0 and 1000 dollars.");
    setNote(""); setRun({ csv, price });
  };
  return (
    <section>
      <h2>Put a vendor or another model next to ours</h2>
      <p>Let it read the same 40 calls, then paste its answers as CSV: call, field, value, quote. It gets its own columns in the table and competes
        for every field. Without quotes the run still counts, but nobody checks that its words are in the call.</p>
      <label>Answers as CSV
        <textarea rows={6} value={csv} onChange={(e) => setCsv(e.target.value)} placeholder={"call,field,value,quote\nC01,fleet_size,46,We run 46 trucks"} /></label>
      <div className="row">
        <label>Price per call, $ <input type="number" min="0" step="any" value={price} onChange={(e) => setPrice(e.target.value)} /></label>
        <button onClick={example}>Load an invented vendor run</button>
        <button className="main" onClick={add}>Score this run</button>
        {run && <button onClick={() => setRun(null)}>Remove the run</button>}
      </div>
      {note && <p className="error" role="alert">{note}</p>}
      {run && result && <p role="status">The run is in the table, in the last two columns. {result.stopped} answers were stopped by the checks.
        {result.missing > 0 && ` ${result.missing} of 240 answers are missing and count as empty.`}
        {!result.quotes && " It has no quotes, so quotes were not checked."}</p>}
    </section>
  );
}
