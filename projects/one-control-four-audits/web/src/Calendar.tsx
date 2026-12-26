import { useState } from "react";
import type { Answer, Book } from "./types";
import { SHORT, calendarCsv, controlOf, day, dayYear, note, plural, systemOf } from "./words";

export function Calendar({ book, answer }: { book: Book; answer: Answer }) {
  const [owner, setOwner] = useState("");
  const [all, setAll] = useState(false);
  const c = answer.calendar;
  const list = c.list.filter((p) => !owner || p.owner === owner);
  const visible = all ? list : list.slice(0, 12);
  const save = () => {
    const url = URL.createObjectURL(new Blob([calendarCsv(book, list)], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "evidence-calendar.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  return (
    <section className="panel">
      <h2>Ask once for all four audits: {plural(c.shared, "export")} instead of {c.separate}</h2>
      <p className="soft">Four separate audits would ask {c.separate} times, about {Math.round(c.separate_hours)} hours of work for the owners. One export counts for each audit whose window is open that day, and must meet the strictest limit among them. That takes {Math.round(c.hours)} hours. Each date leaves a week in hand if the window has room for it.</p>
      <div className="row">
        <label>Owner <select value={owner} onChange={(e) => setOwner(e.target.value)}><option value="">everyone</option>{[...new Set(book.systems.map((s) => s.owner))].map((o) => <option key={o}>{o}</option>)}</select></label>
        <button onClick={save} disabled={!list.length}>Save as CSV</button>
      </div>
      {list.length ? (
        <div className="scroll" tabIndex={0} role="region" aria-label="Evidence calendar, scrolls sideways">
          <table className="dates">
            <thead><tr><th>Ask on</th><th>Owner</th><th>Export</th><th>System</th><th>Counts for</th><th>Any day from</th></tr></thead>
            <tbody>{visible.map((p) => (
              <tr key={p.control + p.system + p.day}><td className="nowrap" data-label="Ask on"><b>{day(p.day)}</b></td><td data-label="Owner:">{p.owner}</td><td data-label="Export:">{controlOf(book, p.control).name}</td><td data-label="System:">{systemOf(book, p.system).name}</td>
                <td data-label="Counts for">{p.serves.map((r) => <span key={r} className="tag">{SHORT[r]}</span>)}</td><td className="nowrap" data-label="Any day from">{day(p.from)} to {day(p.to)}</td></tr>
            ))}</tbody>
          </table>
        </div>
      ) : <p>Nothing to ask for.</p>}
      {list.length > 12 && <button className="link" onClick={() => setAll(!all)}>{all ? "Show the first 12 only" : `Show all ${list.length}`}</button>}
    </section>
  );
}

export function Note({ book, answer }: { book: Book; answer: Answer }) {
  const text = note(book, answer);
  const [said, setSaid] = useState("");
  const copy = async () => { try { await navigator.clipboard.writeText(text); setSaid("Copied."); } catch { setSaid("The browser did not allow it. Select the text and copy it."); } };
  return (
    <section className="panel">
      <div className="row between"><h2>Note for the CIO and the Audit Committee</h2><button onClick={copy}>Copy the note</button></div>
      <p className="soft" role="status">{said || `Written from the figures above, ${dayYear(book.as_of)}.`}</p>
      <pre>{text}</pre>
    </section>
  );
}
