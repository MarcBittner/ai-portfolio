import { useState } from "react";
import { recordText, type State } from "./store";

export function RecordPage({ state }: { state: State }) {
  const partners = [...new Set(state.streams.map((s) => s.partner))];
  const [chosen, setPartner] = useState(partners[0]);
  const [copied, setCopied] = useState("");
  const partner = partners.includes(chosen) ? chosen : partners[0];
  const text = recordText(state, partner);
  return (
    <>
      <h1>What to tell the partner</h1>
      <p className="lead">A plain record for the agency's own technology lead: which letters use AI, who reads them, and what the log shows. Rules write it from this week's decisions. No model is used.</p>
      <div className="bar">
        <div className="field"><label htmlFor="partner">Partner</label>
          <select id="partner" value={partner} onChange={(e) => { setPartner(e.target.value); setCopied(""); }}>{partners.map((p) => <option key={p}>{p}</option>)}</select></div>
      </div>
      <pre className="paper" id="record">{text}</pre>
      <div className="actions">
        <button onClick={async () => {
          try {
            await navigator.clipboard.writeText(text);
            setCopied("Copied.");
          } catch {
            getSelection()?.selectAllChildren(document.getElementById("record")!);
            setCopied("The browser did not allow copying. The text is selected, so copy it yourself.");
          }
        }}>Copy the record</button>
        <span role="status">{copied}</span>
      </div>
    </>
  );
}
