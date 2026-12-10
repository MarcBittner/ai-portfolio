import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { CLIENT, FIRM, FIRST_BATCH, ITEMS, LATER, TODAY, YEAR, type Upload } from "../src/engagement";
import { matchByRules, type Match } from "../src/match";
import { buildBoard, type Status } from "../src/board";
import type { Reminder, Suggestion } from "../src/assist";
import type { scorecard } from "../src/evals";

type Filed = { upload: Upload; match: Match; note?: string };
const file = (upload: Upload): Filed => ({ upload, match: matchByRules(upload) });
const LABEL: Record<Status, string> = { received: "Received", needs_fix: "Needs a fix", waiting: "Waiting" };
const VERDICT = { accepted: "Accepted", follow_up: "Needs a fix", unmatched: "Not matched", blocked: "Held" };
const title = (id?: string) => ITEMS.find((i) => i.id === id)?.title;

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(((await res.json().catch(() => ({}))) as { error?: string }).error ?? `request failed (${res.status})`);
  return res.json() as Promise<T>;
}

function App() {
  const [filed, setFiled] = useState<Filed[]>(() => FIRST_BATCH.map(file));
  const [draft, setDraft] = useState<Reminder | null>(null);
  const [log, setLog] = useState<string[]>([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [pasted, setPasted] = useState("");
  const [score, setScore] = useState<ReturnType<typeof scorecard> | null>(null);
  useEffect(() => { fetch("/api/scorecard").then((r) => r.json()).then(setScore).catch(() => {}); }, []);

  const rows = buildBoard(filed.map((f) => f.match));
  const open = rows.filter((r) => r.status !== "received");
  const arrived = new Set(filed.map((f) => f.upload.id));
  const note = (s: string) => setLog((l) => [s, ...l]);

  const receive = (u: Upload) => {
    const f = file(u);
    setFiled((all) => [f, ...all]);
    setDraft(null);
    note(`${u.name} arrived: ${VERDICT[f.match.verdict].toLowerCase()}${f.match.itemId ? ` (${title(f.match.itemId)})` : ""}.`);
  };

  const run = async (key: string, job: () => Promise<void>) => {
    setBusy(key);
    setError("");
    try { await job(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  };

  const askModel = (f: Filed) => run(f.upload.id, async () => {
    const s = await post<Suggestion>("/api/suggest", f.upload);
    const said = s.model.used ? `Matched by the model (${s.model.label || "live"}); date and signature checks done by code.` : `${s.model.rejected}${s.model.label ? ` (${s.model.label})` : ""}`;
    setFiled((all) => all.map((x) => (x.upload.id === f.upload.id ? { upload: x.upload, match: s.match, note: said } : x)));
    setDraft(null);
  });

  const fileBy = (f: Filed, itemId: string) => {
    const item = ITEMS.find((i) => i.id === itemId);
    if (!item) return;
    const match: Match = { uploadId: f.upload.id, itemId, verdict: "accepted", by: "rules", reason: "A reviewer filed this.", months: item.rule.kind === "months" ? Array.from({ length: item.rule.to - item.rule.from + 1 }, (_, i) => (item.rule as { from: number }).from + i) : undefined };
    setFiled((all) => all.map((x) => (x.upload.id === f.upload.id ? { upload: x.upload, match } : x)));
    setDraft(null);
    note(`Reviewer filed ${f.upload.name} under ${item.title}.`);
  };

  const writeReminder = (live: boolean) => run(live ? "live" : "draft", async () => {
    setDraft(await post<Reminder>("/api/reminder", { live, outstanding: open.map((r) => ({ id: r.item.id, note: r.note })) }));
  });

  return (
    <main>
      <header>
        <h1>Client Request Tracker</h1>
        <p>{FIRM} asked <b>{CLIENT}</b> for eight documents for the {YEAR} year-end review. Today is {TODAY}. Files are matched to requests, checked, and whatever is still open goes into one reminder.</p>
      </header>

      <div className="stats">
        {(["received", "needs_fix", "waiting"] as Status[]).map((s) => <div key={s} className={`stat ${s}`}><b data-testid={`count-${s}`}>{rows.filter((r) => r.status === s).length}</b> {LABEL[s]}</div>)}
        <div className="stat late"><b>{rows.filter((r) => r.overdue).length}</b> Past due</div>
      </div>

      <h2>1. Request list</h2>
      <div className="scroll"><table>
        <thead><tr><th>Request</th><th>Who</th><th>Due</th><th>Status</th><th>What code found</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.item.id}>
            <td><b>{r.item.title}</b><br /><span className="muted">{r.item.ask}</span></td>
            <td>{r.item.owner}</td>
            <td className={r.overdue ? "overdue" : ""}>{r.item.due}</td>
            <td><span className={`pill ${r.status}`}>{LABEL[r.status]}</span></td>
            <td>{r.note}</td>
          </tr>
        ))}</tbody>
      </table></div>

      <h2>2. Client uploads</h2>
      <p className="muted">Press a file to have the client send it:</p>
      <div className="row">{LATER.map((u) => <button key={u.id} disabled={arrived.has(u.id)} onClick={() => receive(u)}>+ {u.name}</button>)}</div>
      <details>
        <summary>Or paste the text of your own file</summary>
        <textarea value={pasted} onChange={(e) => setPasted(e.target.value)} maxLength={4000} placeholder={"Accounts payable aging as of December 31, 2026"} />
        <button disabled={!pasted.trim()} onClick={() => { receive({ id: `p${filed.length}`, name: `pasted-${filed.length}.txt`, text: pasted }); setPasted(""); }}>Upload</button>
      </details>
      <div className="files">{filed.map((f) => (
        <div key={f.upload.id} className={`file ${f.match.verdict}`} data-testid={`file-${f.upload.id}`}>
          <div className="row spread"><b>{f.upload.name}</b><span className={`pill ${f.match.verdict}`}>{VERDICT[f.match.verdict]}</span></div>
          {f.match.itemId && <p>Filed under: {title(f.match.itemId)}</p>}
          <p>{f.match.reason}</p>
          {f.match.evidence && <p className="quote">“{f.match.evidence}”</p>}
          {f.note && <p className="model">{f.note}</p>}
          <details><summary>File text</summary><pre>{f.upload.text}</pre></details>
          {f.match.verdict === "unmatched" && (
            <div className="row">
              <button className="primary" disabled={!!busy} onClick={() => askModel(f)}>{busy === f.upload.id ? "Asking the model…" : "Ask the model"}</button>
              <select value="" aria-label="File by hand" onChange={(e) => fileBy(f, e.target.value)}>
                <option value="">File by hand…</option>
                {ITEMS.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}
              </select>
            </div>
          )}
        </div>
      ))}</div>

      <h2>3. Remind about the rest</h2>
      <div className="row">
        <button className="primary" disabled={!!busy} onClick={() => writeReminder(false)}>Draft reminder ({open.length} open)</button>
        <button disabled={!!busy} onClick={() => writeReminder(true)}>{busy === "live" ? "Model is writing…" : "Draft with the model"}</button>
      </div>
      {error && <p className="flag">{error}</p>}
      {draft && (
        <div className="mail">
          <p><b>{draft.subject}</b></p>
          <pre>{draft.body}</pre>
          <p className="muted">{draft.model.used ? `Opening written by the model (${draft.model.label || "live"}). The list is built by code.` : draft.model.rejected ? `${draft.model.rejected} Standard opening used.` : "Standard opening. The list is built by code."}</p>
          <button className="primary" onClick={() => { note(`Reminder approved: “${draft.subject}” (simulated, no email sent).`); setDraft(null); }}>Approve and send (simulated)</button>
        </div>
      )}

      <h2>Activity</h2>
      {log.length ? <ul data-testid="log">{log.map((l, i) => <li key={log.length - i}>{l}</li>)}</ul> : <p className="muted">Nothing yet.</p>}

      <h2>How often is the matching right?</h2>
      {score && (
        <>
          <table className="score">
            <thead><tr><th>Expected result</th><th>Labelled files</th><th>Correct</th></tr></thead>
            <tbody>{score.classes.map((c) => <tr key={c.verdict}><td>{VERDICT[c.verdict]}</td><td>{c.cases}</td><td>{c.correct}</td></tr>)}</tbody>
          </table>
          <p><b>Wrongly accepted: {score.falseAccepts}.</b> Rules alone miss: {score.misses.map((m) => m.name).join(", ") || "none"}. These are the files a person or the model has to place.</p>
        </>
      )}
      <p className="muted">All names and figures are made up.</p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
