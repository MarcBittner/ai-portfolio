import { useEffect, useRef, useState } from "react";
import { call } from "./api";
import type { Note, Plan } from "./types";

export function MondayNote({ plan, order }: { plan: Plan; order: string[] }) {
  const [note, setNote] = useState<Note | null>(null);
  const [state, setState] = useState("");
  const latest = JSON.stringify([plan, order]);
  const current = useRef(latest);
  current.current = latest;
  useEffect(() => { setNote(null); setState(""); }, [latest]);
  const write = async () => {
    setState("Writing…"); setNote(null);
    const [got, say] = await call<Note>("note", { plan, order }).then((n) => [n, ""] as const, (e: Error) => [null, e.message] as const);
    if (current.current === latest) { setNote(got); setState(say); }
  };
  return (
    <section>
      <h2>Monday note to the division lead</h2>
      <p className="hint">Written from the order on screen. Nothing is sent.</p>
      <button disabled={state === "Writing…"} onClick={write}>Write the note</button> {state && <span role="status">{state}</span>}
      {note && <>
        <p><span className={note.by_model ? "tag ok" : "tag wait"}>{note.by_model ? `Worded by a model: ${note.source}` : "Written by fixed rules, no model"}</span> {note.checked}</p>
        <pre>{note.text}</pre>
      </>}
    </section>
  );
}

export function OwnPlan({ plan, apply }: { plan: Plan; apply: (p: Plan) => void }) {
  const [text, setText] = useState("");
  const [say, setSay] = useState({ bad: false, text: "" });
  const run = async (job: () => Promise<string>) => {
    try { setSay({ bad: false, text: await job() }); } catch (e) { setSay({ bad: true, text: (e as Error).message }); }
  };
  return (
    <section>
      <h2>Use your own plan</h2>
      <p className="hint">Up to 8 reports and 8 builds. The plan is kept in this browser tab. The server writes no copy to disk.</p>
      <textarea rows={8} aria-label="Plan as YAML" value={text} placeholder="Press “Show this plan as YAML”, change it, then apply it." onChange={(e) => setText(e.target.value)} />
      <div className="row">
        <button className="quiet" onClick={() => run(async () => { setText((await call<{ text: string }>("yaml", { plan })).text); return "This is the plan on screen."; })}>Show this plan as YAML</button>
        <input type="file" accept=".yaml,.yml" aria-label="Open a YAML file" onChange={async (e) => { const f = e.target.files?.[0]; if (f) setText(await f.text()); }} />
        <button disabled={!text.trim()} onClick={() => run(async () => { apply((await call<{ plan: Plan }>("parse", { text })).plan); return "Applied. The queue as asked is now the order of the builds in this file."; })}>Apply this plan</button>
      </div>
      {say.text && <p role={say.bad ? "alert" : "status"}>{say.text}</p>}
    </section>
  );
}
