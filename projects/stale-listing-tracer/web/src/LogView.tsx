import { useState } from "react";
import { sampleLog } from "./api";
import type { Investigation } from "./types";
import { homes, lines } from "./view";

const FIELDS: [string, string, string][] = [
  ["feed.published", "ver, status, price", "The feed lists this version of a home"],
  ["feed.received", "ver, status, price, msg", "A message with it reached you"],
  ["store.checkpoint", "ver, status, price", "Store and index agreed on this at the start"],
  ["store.write", "ver, msg", "Written to the listing store"],
  ["index.write", "ver, msg", "Written to the search index"],
  ["page.evict", "ver, msg", "The saved page was cleared"],
  ["page.fill", "ver, ttl_s, ms", "A page was saved, ms after it read the store"],
  ["page.hit", "ver", "A visitor got the saved page"],
];

interface Props {
  own: string | null; text: string; setText: (t: string) => void; data: Investigation | null; error: string; busy: boolean;
  use: (text: string | null) => void; show: () => void;
}

export default function LogView({ own, text, setText, data, error, busy, use, show }: Props) {
  const [problem, setProblem] = useState("");
  const load = (from: Promise<string>) => from.then((t) => { setText(t); setProblem(""); }).catch((e) => setProblem(e.message));
  return (
    <div className="own">
      <h2>Trace a log of your own</h2>
      <p>One JSON object per line. Start from the sample, change a line, and trace it again. The log stays in this browser tab;
        the server reads it, answers and forgets it.</p>
      <div className="row">
        <button onClick={() => load(sampleLog())}>Load the sample log</button>
        <label className="file">Open a file
          <input type="file" accept=".log,.txt,.json,.jsonl,.ndjson" onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) load(file.size > 1_500_000 ? Promise.reject(new Error("The file is larger than 1.5 MB.")) : file.text());
          }} /></label>
      </div>
      <label className="paste">Log lines
        <textarea value={text} rows={14} spellCheck={false} onChange={(e) => setText(e.target.value)}
          placeholder='{"ts": "2026-03-12T08:12:06Z", "svc": "store", "op": "write", "home": "H-1", "ver": 7, "msg": "m-2"}' /></label>
      <div className="row">
        <button className="primary" disabled={!text.trim() || busy} onClick={() => use(text)}>Trace this log</button>
        {own !== null && <button onClick={() => use(null)}>Back to the sample</button>}
      </div>
      {problem && <p className="result bad" role="alert">{problem}</p>}
      {own !== null && own === text && data && !error && !busy && (
        <div className={data.problem_count ? "result bad" : "result good"} role="status">
          <p>{lines(data.log_lines)} read, {homes(data.homes.length)}, {data.homes.filter((h) => h.verdict === "wrong").length} wrong.
            {data.problem_count > 0 && ` Not used: ${lines(data.problem_count)}${data.problem_count > data.problems.length ? `. The first ${data.problems.length}:` : "."}`}</p>
          {data.problem_count > 0 && <ul>{data.problems.map((p) => <li key={p.line}>Line {p.line}: {p.reason}</li>)}</ul>}
          <button onClick={show}>Show the homes</button>
        </div>
      )}
      <h3>Lines this tool reads</h3>
      <p>Every line has <code>ts</code>, <code>svc</code>, <code>op</code>, <code>home</code> and <code>ver</code>, the version
        number the feed gave the home. A write or clear that failed has <code>"result": "error"</code>. Clocks of the
        services must agree.</p>
      <div className="scroll"><table>
        <thead><tr><th>svc.op</th><th>Fields</th><th>Meaning</th></tr></thead>
        <tbody>{FIELDS.map(([k, f, m]) => <tr key={k}><th><code>{k}</code></th><td><code>{f}</code></td><td>{m}</td></tr>)}</tbody>
      </table></div>
      <p>Status is one of for_sale, pending, sold, off_market. At most 5,000 lines.</p>
    </div>
  );
}
