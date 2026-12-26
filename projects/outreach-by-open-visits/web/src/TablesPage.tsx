import { useState } from "react";
import { TABLES, type Table, type Texts } from "./api.ts";

const TITLES: Record<Table, string> = { customers: "Customers who are due", visits: "Open visits", history: "Past texts and answers" };
const HELP: Record<Table, string> = {
  customers: "reason is any short word, such as estimate or maintenance. Leave last_texted_days empty if there was no text, and next_visit if nothing is booked.",
  visits: "One line for each open visit. window is written as 8-12 or 12-4. A customer can only get a visit of the same trade.",
  history: "How many homeowners were texted for each reason, and how many of them said yes. May hold only the header line.",
};

export function TablesPage({ draft, setDraft, check }: { draft: Texts; setDraft: (t: Texts) => void; check: (t: Texts) => Promise<void> }) {
  const [at, setAt] = useState<Table>("customers");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true); setError("");
    const { customers, visits, history } = draft;
    try { await check({ customers, visits, history }); } catch (e) { setError((e as Error).message); setBusy(false); }
  };
  const open = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > 400_000) return setError(`${file.name} is larger than 400 KB.`);
    const text = await file.text();
    setError(""); setDraft({ ...draft, [at]: text });
  };
  const pick = (t: Table) => {
    setAt(t);
    if (innerWidth <= 900) requestAnimationFrame(() => document.getElementById("pad")?.scrollIntoView({ block: "start" }));
  };
  return (
    <div className="tables">
      <section className="lead">
        <h1>The tables behind the plan</h1>
        <p className="answer">Edit them or paste your own with the same columns. They go to the server for each answer and are not kept there. A new plan starts the week again.</p>
        <p className="acts"><button className="go" onClick={run} disabled={busy}>{busy ? "Checking…" : "Plan with these tables"}</button></p>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      <div className="editor">
        <aside>{TABLES.map((t) => <button key={t} className={at === t ? "file on" : "file"} onClick={() => pick(t)}>{TITLES[t]}</button>)}</aside>
        <div id="pad"><label className="pad"><span><b>{TITLES[at]}.</b> {HELP[at]}</span>
          <textarea spellCheck={false} value={draft[at]} onChange={(e) => setDraft({ ...draft, [at]: e.target.value })} /></label>
          <label className="up">Open a CSV file instead <input type="file" accept=".csv" onChange={(e) => { void open(e.target.files?.[0]); e.target.value = ""; }} /></label></div>
      </div>
    </div>
  );
}
