import { useState } from "react";
import { call, type About, type LenderRule } from "./api";

export function OwnFiles({ about, lender, onStarted }: { about: About; lender: LenderRule; onStarted: (id: string) => void }) {
  const [files, setFiles] = useState<{ current?: File; next?: File }>({});
  const [fetched, setFetched] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const send = async () => {
    if (!files.current || !files.next) return;
    if (files.current.size + files.next.size > about.most_own_bytes) return setProblem("The two files together may hold at most 5 MB.");
    setSending(true);
    try {
      const [current, next] = await Promise.all([files.current.text(), files.next.text()]);
      onStarted((await call<{ id: string }>("/api/own", { current, next, lender_rule: lender, ...(fetched ? { fetched_on: fetched } : {}) })).id);
    } catch (e) { setProblem((e as Error).message); setSending(false); }
  };
  return (
    <section id="own" className="panel">
      <h2>Use your own files</h2>
      <p>One sandbox file from each supplier, at most 5 MB together. They are kept in memory for this session and removed within an hour. They are never written to the database or a log.</p>
      <p>For private data, run the same check on your own machine: <code>python -m switchcheck old.json new.json --defs defs/v2.yaml</code></p>
      <form onSubmit={(e) => { e.preventDefault(); void send(); }}>
        <div className="row">
          <label>Current supplier <input type="file" accept=".json,.csv" required onChange={(e) => setFiles({ ...files, current: e.target.files?.[0] })} /></label>
          <label>New supplier <input type="file" accept=".json,.csv" required onChange={(e) => setFiles({ ...files, next: e.target.files?.[0] })} /></label>
          <label>Day of the fetch, if the files do not say <input type="date" value={fetched} onChange={(e) => setFetched(e.target.value)} /></label>
          <button disabled={sending}>Compare these files</button>
        </div>
      </form>
      {problem && <p role="alert">{problem}</p>}
      <details>
        <summary>What a file may look like</summary>
        <ul>
          <li>The supplier's own JSON for one person: <code>{'{ "accounts": [...], "transactions": [...] }'}</code>.</li>
          <li>Several people: <code>{'{ "people": [{ "person": "A", "fetched_at": "2026-12-15", "payload": { ... } }] }'}</code>. Try it with this <a href="/api/example/current.json">current file</a> and this <a href="/api/example/new.json">new file</a>.</li>
          <li>CSV with the columns person, account, account_type, date, amount, direction, description, status. Direction is in or out, status is posted or pending. A row with the status balance gives the account balance on the day of the fetch.</li>
        </ul>
        <p>The three rules are on for your own files.</p>
      </details>
    </section>
  );
}
