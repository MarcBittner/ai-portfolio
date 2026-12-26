import { useEffect, useRef, useState } from "react";
import type { Report, Verdict, Work } from "./types";

interface Props { work: Work; report: Report; chosen?: Verdict; added: number[]; busy: boolean;
  change: (w: Work, what: string) => Promise<boolean> }

export function ScriptPane({ work, report, chosen, added, busy, change }: Props) {
  const [draft, setDraft] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => setDraft(null), [work.script]);
  const steps = new Map((chosen?.steps ?? []).map((s, i) => [s.line, i + 1]));
  const promise = new Set(report.promises.map((p) => p.line));
  const unread = new Set(report.unread.map((p) => p.line));
  const fresh = new Set(added);
  const target = chosen?.steps.at(-1)?.line ?? added[0];
  useEffect(() => {
    const row = box.current?.querySelector<HTMLElement>(`[data-line="${target}"]`);
    if (row && box.current) box.current.scrollTop = row.offsetTop - box.current.clientHeight / 2;
  }, [target, work.script]);
  const bad = chosen?.state === "broken";
  return (
    <section>
      <h2>The agent's script</h2>
      <p className="legend"><span className="k promise">asks, does not lock</span><span className="k lock">locks</span>
        <span className="k step">step on the way</span>{added.length > 0 && <span className="k fresh">just added</span>}
        {unread.size > 0 && <span className="k unread">not read</span>}</p>
      {draft === null ? <>
        <div className="script" ref={box} tabIndex={0} aria-label="Agent script">
          {work.script.split("\n").map((line, i) => {
            const n = i + 1;
            const kind = steps.has(n) ? `step ${bad ? "bad" : ""}` : unread.has(n) ? "unread" : fresh.has(n) ? "fresh" : promise.has(n) ? "promise"
              : line.trim().startsWith("available when") ? "lock" : "";
            return <div key={n} data-line={n} className={`ln ${kind}`}><i>{steps.has(n) ? `${steps.get(n)}▸` : ""}{n}</i><code>{line || " "}</code></div>;
          })}
        </div>
        <div className="row"><button onClick={() => setDraft(work.script)}>Edit or paste a script</button></div>
        {unread.size > 0 && <p className="error">Lines this app does not read, so no rule is called safe: {report.unread.slice(0, 8).map((u) => `${u.line} (${u.text})`).join("; ")}{report.unread.length > 8 && ` and ${report.unread.length - 8} more`}.</p>}
      </> : <>
        <textarea aria-label="Edit the agent script" spellCheck={false} value={draft} maxLength={80000} onChange={(e) => setDraft(e.target.value)} />
        <div className="row"><button className="go" disabled={busy || draft === work.script} onClick={() => void change({ ...work, script: draft }, "Your script.")}>Check this script</button>
          <button onClick={() => setDraft(null)}>Drop my edits</button></div>
        <p className="soft">Agent Script with spaces for indents. The script is kept in this browser and sent to the server only to be checked.</p>
      </>}
    </section>
  );
}
