import { useEffect, useState } from "react";
import { type ApiError, call, type Files } from "./api";

const ABOUT: [keyof Files, string, string][] = [
  ["groups", "Groups", "One row for each site and function: what data they handle, whether a tool is approved for it, who backs it."],
  ["people", "People", "Staff numbers only. A column headed name, email or phone is refused."],
  ["usage", "Weekly use", "One row for each person, week and task. Blocked counts prompts stopped by the data rule."],
  ["workflows", "Tasks", "Minutes before, with AI and to check, and how often it was timed."],
];

export function FilesTab({ current, use }: { current: Files | null; use: (f: Files) => Promise<void> }) {
  const [files, setFiles] = useState<Files | null>(current);
  const [problems, setProblems] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!current) call<Files>("/api/sample").then((f) => setFiles((old) => old ?? f)).catch((e: Error) => setProblems([e.message]));
  }, [current]);
  const check = async () => {
    if (!files) return;
    setBusy(true);
    setProblems([]);
    try { await use(files); } catch (e) {
      const x = e as ApiError;
      setProblems(x.problems?.length ? x.problems : [x.message]);
    } finally { setBusy(false); }
  };
  return (
    <>
      <h1>Use your own export.</h1>
      <p className="lead">Edit the text, paste over it, or choose a CSV file. The files stay in this browser tab and are read again
        for each answer. The server keeps none of them.</p>
      {files && (
        <div className="files">
          {ABOUT.map(([k, title, about]) => (
            <div key={k}>
              <h2><label htmlFor={`file-${k}`}>{title}</label></h2>
              <p className="muted">{about}</p>
              <input type="file" accept=".csv,text/csv,text/plain" aria-label={`Choose a file for ${title}`} onChange={async (e) => {
                const f = e.target.files?.[0];
                if (!f) return;
                const text = await f.text();
                setFiles((old) => old && { ...old, [k]: text });
              }} />
              <textarea id={`file-${k}`} spellCheck={false} value={files[k]} onChange={(e) => setFiles({ ...files, [k]: e.target.value })} />
            </div>
          ))}
        </div>
      )}
      {problems.length > 0 && <div className="alert" role="alert"><b>The files were not used:</b>
        <ul>{problems.map((p, i) => <li key={i}>{p}</li>)}</ul></div>}
      <button className="main" disabled={busy || !files} onClick={check}>{busy ? "Checking…" : "Use these files"}</button>
    </>
  );
}
