import { useRef, useState } from "react";
import { Num } from "./App";
import { post } from "./model";

type Role = "time" | "order" | "message" | "channel" | "status";
type Columns = Record<Role, string> & { statuses: Record<string, string> };
type LogCase = { order: string; outcome: "twice" | "no receipt" | "late"; gap: number | null; after: number | null; events: { message: string; status: string; word: string; channel: string; at: number }[] };
type Read = {
  by: "model" | "rules" | "you"; label: string; reason: string; columns: Columns; all_columns: string[]; problems: string[];
  report: null | { entries: number; orders: number; receipts: number; repeats: number; backwards: number; count: Record<"ok" | "twice" | "no receipt" | "late", number>; cases: LogCase[]; waits: { wait: number; after: number; share: number }[] };
};
const ROLES: [Role, string][] = [["time", "Time"], ["order", "Your order or customer number"], ["message", "Provider's message id"], ["status", "Status"], ["channel", "Channel (not needed)"]];
const MEANS = [["", "choose"], ["sent", "on its way"], ["delivered", "delivered"], ["read", "read"], ["failed", "failed"], ["ignore", "leave out"]];

export function LogView() {
  const [text, setText] = useState("");
  const [deadline, setDeadline] = useState(120);
  const [got, setGot] = useState<Read | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(0);

  const turn = useRef(0);  // only the newest answer counts, and none after the text has changed
  const fresh = (t: string) => { turn.current++; setText(t); setGot(null); setError(""); setBusy(false); };

  const read = async (t: string, columns: Columns | null, d = deadline) => {
    const mine = ++turn.current;
    setBusy(true); setError("");
    try { const r = await post<Read>("/api/read-log", { text: t, columns, deadline: d }); if (mine === turn.current) { setGot(r); setOpen(0); } }
    catch (e) { if (mine === turn.current) { setError((e as Error).message); if (!columns) setGot(null); } }
    finally { if (mine === turn.current) setBusy(false); }
  };
  const sample = async () => {
    setError("");
    try { const r = await fetch("/api/sample-log"); if (!r.ok) throw new Error(); fresh(String((await r.json()).text)); }
    catch { setError("The sample could not be loaded. Try again in a moment."); }
  };
  const file = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 3_000_000) { setError("The file is larger than 3 MB. Take one hour or one day of the log."); return; }
    fresh(await f.text());
  };
  const set = (part: Partial<Columns>) => got && void read(text, { ...got.columns, ...part });
  const r = got?.report;
  return (
    <section className="log">
      <h2>Check a log you already have</h2>
      <p>Paste callbacks or delivery receipts as CSV, as a JSON list, or with one JSON object on each line. The columns can have other names. An order number must stand for one notice, or two different notices count as two messages. The log is read in memory and not kept.</p>
      <div className="row"><button onClick={sample}>Load the sample log</button><label className="upload">Open a file<input type="file" accept=".csv,.json,.jsonl,.ndjson,.log,.txt" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label></div>
      <textarea aria-label="Log" rows={8} spellCheck={false} value={text} placeholder={"time,order,message,status\n2026-11-27T17:00:00Z,A-17,msg-1,queued"} onChange={(e) => fresh(e.target.value)} />
      <div className="row"><button className="fix" disabled={busy || !text.trim()} onClick={() => read(text, null)}>{busy ? "Reading..." : "Read this log"}</button>
        <label>Late after <Num label="Late after, seconds" value={deadline} min={5} max={86400} whole onChange={(d) => { setDeadline(d); if (got) void read(text, got.columns, d); }} /> seconds</label></div>
      {error && <p className="error" role="alert">{error}</p>}
      {got && (
        <>
          <h3>Which column is what</h3>
          <p className="by">{got.by === "model" ? `Chosen by a language model (${got.label}). It saw column names, the shape of values, and short words that repeat, such as statuses. It did not see whole rows. Every row could be read with its choice.` : got.by === "rules" ? `Chosen by fixed rules, not a model. ${got.reason}` : "Chosen by you."}</p>
          <div className="fields">{ROLES.map(([role, name]) => <label key={role}>{name}<select value={got.columns[role]} onChange={(e) => set({ [role]: e.target.value })}><option value="">{role === "channel" ? "none" : "choose"}</option>{got.all_columns.map((c) => <option key={c}>{c}</option>)}</select></label>)}</div>
          {Object.keys(got.columns.statuses).length > 0 && <div className="fields words">{Object.entries(got.columns.statuses).map(([w, m]) => <label key={w}>{w || "(empty)"} means<select value={m} onChange={(e) => set({ statuses: { ...got.columns.statuses, [w]: e.target.value } })}>{MEANS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>)}</div>}
          {got.problems.length > 0 && <div className="error"><b>The log cannot be checked yet.</b><ul>{got.problems.map((p) => <li key={p}>{p}</li>)}</ul></div>}
        </>
      )}
      {r && (
        <>
          <h3>{r.count.twice ? `${r.count.twice} of ${r.orders} customers got more than one message` : `None of ${r.orders} customers got two messages`}</h3>
          <p>{r.count["no receipt"]} have no delivery receipt, {r.count.late} got the first message late, and {r.count.ok} got one in time. Of {r.entries} entries, {r.repeats} came again and {r.backwards} moved a status backwards. A log shows receipts, not phones: a lost receipt looks like a lost message here.</p>
          {r.waits.length > 0 && <><h3>If the SMS goes out after</h3>
            <div className="scroll"><table className="waits"><thead><tr><th>Wait</th><th>First messages still without a receipt</th><th>Share of the {r.receipts} delivered</th></tr></thead><tbody>{r.waits.map((w) => <tr key={w.wait}><td>{w.wait} s</td><td>{w.after}</td><td>{w.share}%</td></tr>)}</tbody></table></div>
            <p>All of these first messages were delivered in the end. Without a cancel, an SMS after this wait would have been a second message.</p></>}
          {r.cases.length > 0 && <><h3>Orders to look at</h3>
            <ul className="cases">{r.cases.slice(0, 30).map((c, i) => <li key={c.order}><button aria-expanded={open === i} onClick={() => setOpen(open === i ? -1 : i)}>{c.order}: {c.outcome === "twice" ? `two messages, ${c.gap} s apart` : c.outcome === "late" ? `first message after ${c.after} s` : "no delivery receipt"}</button>
              {open === i && <div className="scroll"><table className="waits"><tbody>{c.events.map((e, n) => <tr key={n}><td>{e.at.toFixed(1)} s</td><td>{e.message}</td><td>{e.channel}</td><td>{e.word}</td></tr>)}</tbody></table></div>}</li>)}</ul>
            {r.cases.length > 30 && <p>The first 30 are shown.</p>}</>}
        </>
      )}
    </section>
  );
}
