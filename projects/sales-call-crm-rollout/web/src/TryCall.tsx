import { useEffect, useState } from "react";
import { post } from "./api";
import type { Plan, Sample, Trial } from "./types";

const EXAMPLES: Record<string, string> = {
  "A plain call": `Rep: How many vehicles do you run?
Buyer: We run 67 trucks, all on RoadTally.
Rep: When does that contract end?
Buyer: It ends in February 2027.
Buyer: We failed an inspection because two logs were missing.
Rep: Who signs?
Buyer: Nora Winther signs.
Rep: November 12 for the demo?
Buyer: Good.`,
  "A call full of corrections": `Rep: I have 90 trucks for you.
Buyer: That was before the sale. Thirty went with the south yard.
Rep: Still on FleetBeam?
Buyer: TruckLedger since spring. One year deal, signed on the first of May.
Buyer: Everybody offers me cameras. I need trucks that don't break down.
Rep: And Paul Ostrow signs?
Buyer: Paul left. It's Greta Lindholm now.
Rep: Thursday?
Buyer: Thursday I'm in court. The day after.`,
};
const ACTION = { auto: "Writes itself", confirm: "Rep confirms", ask: "Rep is asked" } as const;
const BY: Record<string, string> = { rules: "Rules", small: "Small model", large: "Large model" };

export function TryCall({ plan, sample }: { plan: Plan; sample: Sample }) {
  const [text, setText] = useState(EXAMPLES["A plain call"]);
  const [date, setDate] = useState("2026-11-03");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [got, setGot] = useState<Trial | null>(null);

  // A result belongs to the plan it ran through.
  useEffect(() => setGot(null), [plan]);

  const run = async () => {
    setBusy(true); setError("");
    const routes = Object.fromEntries(Object.entries(plan.fields).map(([f, v]) => [f, v.chosen]));
    const modes = Object.fromEntries(Object.entries(plan.fields).map(([f, v]) => [f, v.mode]));
    try { setGot(await post<Trial>("/api/try", { text, date, routes, modes })); }
    catch (e) { setGot(null); setError(e instanceof Error ? e.message : "That did not work."); }
    setBusy(false);
  };
  const change = (t: string) => { setText(t); setGot(null); setError(""); };

  return (
    <section>
      <h2>Try the plan on a call</h2>
      <p>Paste a call or take one of ours. It runs through the plan above, the way the finished tool would. Nothing is written anywhere.
        {!sample.model && " No model is connected here, so plain rules answer and the rep is asked for the rest."}</p>
      <div className="row">{Object.keys(EXAMPLES).map((k) => <button key={k} onClick={() => change(EXAMPLES[k])}>{k}</button>)}</div>
      <div className="try">
        <div>
          <label>Call, with Rep: or Buyer: before each line
            <textarea rows={11} maxLength={12000} value={text} onChange={(e) => change(e.target.value)} /></label>
          <div className="row"><label>Day of the call <input type="date" value={date} onChange={(e) => { setDate(e.target.value); setGot(null); }} /></label>
            <button className="main" disabled={busy} onClick={run}>{busy ? "Reading the call..." : "Run this call"}</button></div>
          {error && <p className="error" role="alert">{error}</p>}
        </div>
        <div aria-live="polite">{got ? <>
          <p className={"source " + got.by}>{got.note}</p>
          <div className="scroll"><table className="result">
            <thead><tr><th>CRM field</th><th>Value</th><th>What happens</th><th>Why</th></tr></thead>
            <tbody>{Object.entries(got.fields).map(([f, r]) => <tr key={f}>
              <td className="what">{sample.fields[f]}</td><td><b>{r.value || "empty"}</b></td>
              <td><span className={"badge " + (r.action === "ask" ? "hand" : r.action)}>{ACTION[r.action]}</span></td>
              <td>{r.by && `${BY[r.by]}: "${r.quote}" `}{r.note}</td></tr>)}</tbody></table></div></>
          : <p className="empty">Press "Run this call" to see what would be written, what the rep confirms and what the rep is asked.</p>}</div>
      </div>
    </section>
  );
}
