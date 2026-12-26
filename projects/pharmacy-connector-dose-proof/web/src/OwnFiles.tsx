import { useState } from "react";
import type { Files, Match } from "./api";

const NAMES: Record<string, string> = {
  rx: "Order number", drug: "Drug name", strength: "Strength", unit: "Unit", qty: "Quantity", sig: "Directions",
  weighed: "Powder weighed", units: "Tablets made", potency: "Lot potency", dilution: "Dilution",
};
const NEEDED = { orders: ["rx", "drug", "strength", "qty", "sig"], sheets: ["rx", "weighed"] };
const BOXES: [keyof Files, string, string][] = [
  ["past", "Past orders", "The export of the order system, for orders that are already made."],
  ["sheets", "Signed worksheets", "What was weighed for each of them, in mg. A column name ending in g is read as grams."],
  ["today", "Today's export", "The next file the connector would get."],
  ["ingredients", "Ingredients", "Name, words to look for, powder weighed, and milligrams of powder that hold 1 mg of the name."],
];

export function OwnFiles({ files, match, setMatch, use }: { files: Files; match: Match; setMatch: (m: Match) => void; use: (f: Files) => void }) {
  const [draft, setDraft] = useState<Files>({ ...files, after: undefined });
  const [bad, setBad] = useState("");
  const pick = (which: "orders" | "sheets", field: string, name: string) => {
    const next = { ...match[which], [field]: name };
    setMatch({ ...match, [which]: next, [which + "_missing"]: NEEDED[which].filter((f) => !next[f]).map((f) => NAMES[f].toLowerCase()) });
  };
  const upload = async (key: keyof Files, f?: File) => {
    if (!f) return;
    if (f.size > 400_000) { setBad(`${f.name} is larger than 400 KB.`); return; }
    setBad("");
    const text = await f.text();
    setDraft((d) => ({ ...d, [key]: text }));
  };
  return (
    <section id="own">
      <h2>Your own files</h2>
      <p>Take the patient's name out first. Paste, edit or choose CSV files, then press the button. The text is sent to the server to be worked on and is not kept.</p>
      <div className="two">
        {BOXES.map(([key, title, help]) => (
          <div key={key}>
            <label htmlFor={"f-" + key}><b>{title}</b></label>
            <small>{help}</small>
            <textarea id={"f-" + key} rows={6} spellCheck={false} value={draft[key] ?? ""} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
            <input type="file" accept=".csv,.txt,.tsv" aria-label={`Choose a file for ${title.toLowerCase()}`} onChange={(e) => void upload(key, e.target.files?.[0])} />
          </div>))}
      </div>
      {bad && <p className="error" role="alert">{bad}</p>}
      <button className="main" onClick={() => use(draft)}>Prove with these files</button>
      <h3>Which column is which</h3>
      <p>Matched by {match.by}. {match.model ? "The model saw column names and masked shapes, not the values." : ""}
        {match.private.length > 0 && ` Not read: ${match.private.join(", ")}.`}</p>
      {match.refused.map((r) => <p key={r} className="held">Refused. {r}.</p>)}
      <div className="two">
        {(["orders", "sheets"] as const).map((w) => (
          <div key={w} className="columns">
            <b>{w === "orders" ? "Past orders" : "Signed worksheets"}</b>
            {Object.entries(match[w]).map(([field, name]) => (
              <label key={field}>{NAMES[field]}
                <select value={name} onChange={(e) => pick(w, field, e.target.value)}>
                  <option value="">{NEEDED[w].includes(field) ? "choose a column" : "not in this file"}</option>
                  {match[w === "orders" ? "orders_head" : "sheets_head"].map((h) => <option key={h}>{h}</option>)}
                </select>
              </label>))}
          </div>))}
      </div>
    </section>);
}
