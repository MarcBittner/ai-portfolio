import { useState } from "react";
import type { Answer, Doc } from "./types";
import { marked, words } from "./view";

export function Papers({ data, busy, start }: { data: Answer; busy: boolean; start: (d: Doc[]) => Promise<boolean> }) {
  const { docs, claims } = data.case;
  const [draft, setDraft] = useState<Doc[] | null>(null);
  const open = new Set(data.view.questions.map((q) => (q.id.startsWith("promise:") ? "promise" : q.id)));
  if (draft) {
    const set = (i: number, part: Partial<Doc>) => setDraft(draft.map((d, k) => (k === i ? { ...d, ...part } : d)));
    const free = () => { let n = 1; while (draft.some((d) => d.id === `paper${n}`)) n++; return `paper${n}`; };
    const ok = draft.length > 0 && draft.every((d) => d.name.trim() && d.text.trim());
    return (
      <section><h2>Your own papers</h2>
        <p className="soft">A name with "order form", "contract" or "agreement" in it counts as the signed paper. The text is kept in this browser
          and sent to the server only to be read. Reading starts a new handover.</p>
        {draft.map((d, i) => <div className="card" key={d.id}>
          <label>Name of the paper<input maxLength={80} value={d.name} onChange={(e) => set(i, { name: e.target.value })} /></label>
          <label>Text<textarea rows={8} maxLength={12000} value={d.text} onChange={(e) => set(i, { text: e.target.value })} /></label>
          <button disabled={draft.length === 1} onClick={() => setDraft(draft.filter((_, k) => k !== i))}>Remove this paper</button></div>)}
        <div className="row"><button className="go" disabled={busy || !ok} onClick={() => void start(draft)}>Read these papers</button>
          <button disabled={draft.length >= 6} onClick={() => setDraft([...draft, { id: free(), name: "Call notes", text: "" }])}>Add a paper</button>
          <button onClick={() => setDraft(null)}>Drop my edits</button></div>
      </section>
    );
  }
  return (
    <section><h2>The papers</h2>
      <p className="soft"><mark>Marked</mark> words were used as proof. <mark className="hot">Orange</mark> ones wait for a decision.</p>
      {docs.map((d) => <div className="card paper" key={d.id}><h3>{d.name}</h3>
        <p>{marked(d.text, claims.filter((c) => c.doc === d.id)).map((p, i) => p.fields.length
          ? <mark key={i} className={p.fields.some((f) => open.has(f) && !(f === "promise" && !data.view.promises.some((x) => x.state === "open" && p.text.includes(x.value)))) ? "hot" : ""} title={p.fields.map(words).join(", ")}>{p.text}</mark>
          : <span key={i}>{p.text}</span>)}</p></div>)}
      <button onClick={() => setDraft(docs)}>Use your own papers</button>
    </section>
  );
}
