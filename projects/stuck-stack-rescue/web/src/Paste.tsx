import { useState } from "react";
import type { Result, Templates } from "./types";

interface Props {
  events: string; templates: Templates; result: Result | null;
  busy: boolean; onRead: (events: string, templates: Templates) => void;
}

/** The reader's own stack: events first, then two templates for every stack found in them. */
export default function Paste({ events: given, templates: start, result, busy, onRead }: Props) {
  const [events, setEvents] = useState(given);
  const [templates, setTemplates] = useState<Templates>(start);
  const put = (stack: string, side: "before" | "attempted", text: string) =>
    setTemplates((t) => ({ ...t, [stack]: { ...(t[stack] ?? { before: "", attempted: "" }), [side]: text } }));

  return (
    <section className="panel">
      <h2>Your own stack</h2>
      <p>Paste the events of the parent stack and of every nested stack that failed, one block after the other. They are
        used for the answer and not stored.</p>
      <pre>aws cloudformation describe-stack-events --output json --stack-name PARENT &gt; events.json{"\n"}
        aws cloudformation describe-stack-events --output json --stack-name NESTED &gt;&gt; events.json</pre>
      <label className="field">Stack events (JSON)
        <textarea rows={8} spellCheck={false} value={events} onChange={(e) => setEvents(e.target.value)} />
      </label>
      <label className="field">Or open a file{" "}
        <input type="file" accept=".json,.txt" onChange={async (e) => {
          const file = e.target.files?.[0];
          if (file) setEvents(await file.text());
        }} />
      </label>
      {result?.stacks.map((s) => (
        <details key={s} open={!result.templates.includes(s)}>
          <summary>Templates of {s} {result.templates.includes(s) ? "(both read)" : "(optional: old names, side effects and "
            + "the correction need them)"}</summary>
          <div className="pair">
            <label className="field">Before the update
              <textarea rows={8} spellCheck={false} value={templates[s]?.before ?? ""}
                onChange={(e) => put(s, "before", e.target.value)} />
            </label>
            <label className="field">Of the failed update
              <textarea rows={8} spellCheck={false} value={templates[s]?.attempted ?? ""}
                onChange={(e) => put(s, "attempted", e.target.value)} />
            </label>
          </div>
        </details>
      ))}
      <button disabled={busy || !events.trim()} onClick={() => onRead(events, templates)}>Read this stack</button>
    </section>
  );
}
