import { useMemo, useState } from "react";
import { Failing, many } from "./App";
import { type Decision, type Input, brief, check, faulty } from "./plan";

type Result = { text: string; error?: string; result?: ReturnType<typeof check> };

export function Agent({ d, input, sample }: { d: Decision; input: Input; sample: boolean }) {
  const task = useMemo(() => brief(input, d), [input, d]);
  const [text, setText] = useState(""), [said, setSaid] = useState(""), [out, setOut] = useState<(Result & { input: Input }) | null>(null);
  const bad = sample ? faulty(d.bridge) : null;
  const run = () => {
    if (!text.trim()) return setOut({ text, input, error: "Paste a schema first." });
    try { setOut({ text, input, result: check(input, text) }); } catch (e) { setOut({ text, input, error: e instanceof Error ? e.message : String(e) }); }
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(task); setSaid("Copied."); } catch { setSaid("The browser did not allow copying. Use Download."); }
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([task], { type: "text/markdown" })), a = document.createElement("a");
    a.href = url; a.download = "release-task.md"; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const now = out && out.text === text && out.input === input ? out : null;
  return <section className="panel"><h2>Hand the bridge to a coding agent, and check what comes back</h2>
    <p className="soft small">The task is written from the plan above. No model is called here. What an agent or a person returns is judged by the same rules as the release.</p>
    <div className="duo"><div><h3>1. The task</h3><p className="row"><button onClick={copy}>Copy the task</button><button onClick={download}>Download</button><span role="status" className="small">{said}</span></p><pre tabIndex={0} className="tall">{task}</pre></div>
      <div><h3>2. The schema that comes back</h3><p className="row">{bad && <button onClick={() => setText(bad)}>Paste a faulty example</button>}<button onClick={() => setText(d.bridge)}>Paste this page's bridge</button></p>
        <textarea aria-label="Returned schema" rows={14} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} placeholder="type Query { ..." />
        <p><button className="go" onClick={run}>Check this schema</button></p></div></div>
    <div aria-live="polite" className="verdict">{now?.error && <p className="error">{now.error}</p>}
      {now?.result && (now.result.failing.length > 0 || now.result.missing.length > 0) && <div className="error"><b>Send it back.</b> {now.result.failing.length ? `${many(new Set(now.result.failing.map((f) => f.app)).size, "installed version")} can still fail.` : "No installed version breaks, but the work is not done."}
        {now.result.missing.length > 0 && <ul>{now.result.missing.slice(0, 12).map((m) => <li key={m}>{m}</li>)}{now.result.missing.length > 12 && <li>and {now.result.missing.length - 12} more</li>}</ul>}</div>}
      {now?.result && now.result.failing.length > 0 && <Failing rows={now.result.failing} />}
      {now?.result && !now.result.failing.length && !now.result.missing.length && now.result.blind.length > 0 && <p className="error"><b>Not known yet.</b> Nothing is missing, but the page cannot judge {now.result.blind.join(", ")}.</p>}
      {now?.result && !now.result.failing.length && !now.result.missing.length && !now.result.blind.length && <p className="pass"><b>Safe for the installed apps, and complete.</b> A person still reviews the code behind it.</p>}</div>
  </section>;
}
