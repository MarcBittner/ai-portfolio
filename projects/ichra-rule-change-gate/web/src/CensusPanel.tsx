import { type ClipboardEvent, useState } from "react";
import { MAX_PEOPLE, parseCensus, writeCensus } from "./core/census";
import type { Book } from "./core/types";

export function CensusPanel({ book, onUse, onClose }: { book: Book; onUse: (b: Book) => void; onClose: () => void }) {
  const [text, setText] = useState(() => writeCensus(book));
  const [errors, setErrors] = useState<string[]>([]);
  const use = () => {
    const r = parseCensus(text);
    if ("errors" in r) setErrors(r.errors);
    else onUse(r.book);
  };
  // The browser's own paste takes more than 30 seconds for 5,000 lines.
  const paste = (e: ClipboardEvent<HTMLTextAreaElement>) => {
    const added = e.clipboardData.getData("text");
    if (added.length < 20_000) return;
    e.preventDefault();
    const { selectionStart, selectionEnd } = e.currentTarget;
    setText(text.slice(0, selectionStart) + added + text.slice(selectionEnd));
  };
  return (
    <section className="panel census" aria-labelledby="census-title">
      <h2 id="census-title">Census</h2>
      <p>One line for each person, up to {MAX_PEOPLE.toLocaleString("en-US")}. Edit it, paste your own, or open a CSV file. The rows stay in this browser. Use invented or masked people.</p>
      <textarea className="code" aria-label="Census as CSV" spellCheck={false} wrap="off" value={text} onChange={(e) => setText(e.target.value)} onPaste={paste} />
      {errors.length > 0 && <ul className="errors" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
      <div className="row">
        <button className="primary" onClick={use}>Replay with these people</button>
        <label className="file">Open a CSV file <input type="file" accept=".csv,text/csv,text/plain" onChange={async (e) => {
          const file = e.target.files?.[0];
          if (!file) return;
          setErrors([]);
          if (file.size > 2_000_000) setErrors(["The file is larger than 2 MB."]);
          else setText(await file.text());
        }} /></label>
        <button onClick={onClose}>Close</button>
      </div>
    </section>
  );
}
