import { useEffect, useState } from "react";
import { call } from "./api";
import type { Desk, Review } from "./types";
import type { Commit } from "./Week";

export function List({ review }: { review: Review }) {
  const [said, setSaid] = useState("");
  return (
    <>
      <h1>Import list</h1>
      <p className="lead">For the person who imports, and for finance. It follows the plan as it stands.</p>
      <div className="buttons"><button className="primary" onClick={async () => {
        try { await navigator.clipboard.writeText(review.memo); setSaid("Copied."); } catch { setSaid("The browser refused. Select the text and copy it."); }
      }}>Copy the list</button><span role="status">{said}</span></div>
      <div className="card memo">{review.memo}</div>
    </>
  );
}

interface Tables { queue: string; production: string; team: string }
const PARTS: [keyof Tables, string, string][] = [
  ["queue", "The queue", "One line for each transport. Objects are separated by spaces. Needed: id, title, released, developer, objects, test, approver, watcher."],
  ["production", "What is live", "The last imports of the same objects. This is how an older release is caught before it undoes a newer one."],
  ["team", "The team", "Each developer and watcher in the queue needs a line here."],
];

export function Own({ desk, busy, commit }: { desk: Desk; busy: boolean; commit: Commit }) {
  const [text, setText] = useState<Tables | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [reading, setReading] = useState(false);
  useEffect(() => {
    let live = true;
    call<Tables>("/api/to-text", desk).then((t) => { if (live) { setText(t); setProblem(null); } }, (e: Error) => { if (live) setProblem(e.message); });
    return () => { live = false; };
  }, [desk]);
  const use = async () => {
    if (!text) return;
    setReading(true); setProblem(null);
    try {
      const failed = await commit((now) => call<Desk>("/api/from-text", { calendar: now.calendar, ...text }), "Your queue is planned");
      if (failed) setProblem(failed); else location.hash = "#/";
    } catch (e) { setProblem((e as Error).message); } finally { setReading(false); }
  };
  return (
    <>
      <h1>Your own queue</h1>
      <p className="lead">Paste your tables or open files. Commas, semicolons and tabs all work. The boxes hold the current queue as an example. The server keeps none of it.</p>
      {text && PARTS.map(([key, name, help]) => (
        <section className="card" key={key}>
          <h2>{name}</h2><p className="muted">{help}</p>
          <label><span>{name} as a table</span>
            <textarea rows={key === "queue" ? 9 : 5} wrap="off" spellCheck={false} maxLength={60000} value={text[key]} onChange={(e) => setText({ ...text, [key]: e.target.value })} /></label>
          <label><span>Or open a file</span><input type="file" accept=".csv,.txt,.tsv,text/plain" onChange={async (e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (!f) return;
            if (f.size > 60000) { setProblem(`${f.name} is larger than 60 KB. Leave out what cannot go this week.`); return; }
            const content = await f.text();
            setText((old) => old && { ...old, [key]: content });
          }} /></label>
        </section>
      ))}
      {problem && <p className="error" role="alert">{problem}</p>}
      <div className="buttons"><button className="primary" disabled={busy || reading || !text} onClick={use}>Plan this queue</button></div>
    </>
  );
}
