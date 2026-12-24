import { useState } from "react";
import { money, type Visit } from "./engine";

export function sheetText(visits: Visit[], days: number): string {
  return visits.map((v, i) => `${i < days ? "VISIT" : "CALL"} ${v.store}, ${money(v.dollars)} open\n${v.todo.map((t) => `- ${t.item} (${money(t.dollars)}): ${t.text}`).join("\n")}`).join("\n\n");
}

export function VisitView({ visits, proven, notesRead, onPick }: { visits: Visit[]; proven: number; notesRead: boolean; onPick: (c: { store: string; item: string }) => void }) {
  const [days, setDays] = useState(2);
  const [copied, setCopied] = useState("");
  const total = visits.reduce((t, v) => t + v.dollars, 0);
  const settled = visits.slice(0, days).reduce((t, v) => t + v.dollars, 0);
  const text = sheetText(visits, days);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied("Copied."); }
    catch { setCopied("The browser did not allow copying. Select the text below."); }
  };
  if (!visits.length) return <section className="visits"><h2>No store needs a visit</h2><p>Every gap is in line or has a proven correction.</p></section>;
  return (
    <section className="visits">
      <h2>Where to spend the days in stores</h2>
      <p>Stores are ordered by the dollars that no paper can settle. Too much food on a shelf counts as well, because somebody has to explain it.</p>
      {(proven > 0 || !notesRead) && <p className="warn">{[!notesRead && "The store notes have not been read yet, and they may answer some of these questions.", proven > 0 && `${proven} proven correction${proven > 1 ? "s are" : " is"} still to be made. ${proven > 1 ? "They are" : "It is"} not on this sheet, because ${proven > 1 ? "they need" : "it needs"} no visit.`].filter(Boolean).join(" ")}</p>}
      <div className="row">
        <label>Days in stores this week <select value={days} onChange={(e) => { setDays(Number(e.target.value)); setCopied(""); }}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
        <button onClick={copy}>Copy the visit sheet</button><span role="status">{copied}</span>
      </div>
      <p className="settles"><b>{Math.min(days, visits.length) === 1 ? "One visit covers" : `${Math.min(days, visits.length)} visits cover`} {money(settled)}</b> of the {money(total)} still open.</p>
      <ol>{visits.map((v, i) => (
        <li key={v.store} className={i < days ? "visit" : "call"}>
          <h3><span>{i < days ? "Visit" : "Call"}</span> {v.store} <em>{money(v.dollars)}</em></h3>
          <ul>{v.todo.map((t) => <li key={t.item}><button className="link" onClick={() => onPick({ store: v.store, item: t.item })}>{t.item}</button> {money(t.dollars)}<p>{t.text}</p></li>)}</ul>
        </li>
      ))}</ol>
      {copied.startsWith("The") && <textarea readOnly rows={12} value={text} aria-label="Visit sheet as text" />}
    </section>
  );
}
