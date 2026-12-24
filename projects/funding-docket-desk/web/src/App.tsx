import { useEffect, useState } from "react";
import { call } from "./api";
import FileDetail from "./FileDetail";
import RuleChange from "./RuleChange";
import type { Docket, Kind } from "./types";
import { dollars, reason, shortDate } from "./view";

export default function App() {
  const [docket, setDocket] = useState<Docket | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [draft, setDraft] = useState<{ file_id: string; kind: Kind; body: string }>({ file_id: "HF-2047", kind: "insurance", body: "" });

  async function run(label: string, work: () => Promise<Docket>) {
    setBusy(label);
    setError("");
    try {
      setDocket(await work());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  useEffect(() => {
    void run("Loading", () => call<Docket>("/api/docket"));
  }, []);

  if (!docket) return <main><p>{error || "Loading…"}</p></main>;
  const t = docket.totals;
  const file = docket.files.find((f) => f.id === open);

  return (
    <main>
      <header>
        <h1>Funding docket desk</h1>
        <p>Homeowner files waiting to fund. Payoff letters, insurance and tax bills are read and checked; clean ones clear themselves, the rest come to you with the reason.</p>
        <div className="row">
          <button className="primary" disabled={!!busy || !docket.waiting_mail} onClick={() => run("Reading documents", () => call<Docket>("/api/inbox/read", {}))}>
            {docket.waiting_mail ? `Read ${docket.waiting_mail} new documents` : "No new documents"}
          </button>
          <button disabled={!!busy} onClick={() => { setOpen(null); void run("Resetting", () => call<Docket>("/api/reset", {})); }}>Reset sample data</button>
          {busy && <span role="status">{busy}…</span>}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
      </header>

      <section className="totals">
        <div><b>{t.ready}</b><span>Ready to fund</span></div>
        <div><b>{t.review}</b><span>Needs review</span></div>
        <div><b>{t.waiting}</b><span>Waiting on documents</span></div>
        <div><b>{t.auto} of {t.received}</b><span>Documents cleared with no hand work</span></div>
      </section>

      <section>
        <h2>Docket</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>File</th><th>Homeowner</th><th>Stage</th><th>Why</th><th>Funds</th><th>Amount</th></tr></thead>
            <tbody>
              {docket.files.map((f) => (
                <tr key={f.id} className={f.id === open ? "selected" : ""}>
                  <td><button className="link" onClick={() => setOpen(f.id)}>{f.id}</button></td>
                  <td>{f.homeowner}</td>
                  <td><span className={`tag ${f.stage.split(" ")[0]}`}>{f.stage}</span></td>
                  <td>{reason(f)}</td>
                  <td>{shortDate(f.funding_date)}</td>
                  <td>{dollars(f.investment)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {file && (
        <FileDetail file={file} busy={!!busy}
          onAccept={(id, note) => run("Saving", () => call<Docket>(`/api/documents/${id}/accept`, { note }))}
          onReject={(id) => run("Saving", () => call<Docket>(`/api/documents/${id}/reject`, {}))} />
      )}

      <section>
        <h2>Add a document</h2>
        <div className="row">
          {docket.replacements.map((r) => (
            <button key={r.label} onClick={() => setDraft({ file_id: r.file_id, kind: r.kind, body: r.body })}>Load: {r.label}</button>
          ))}
        </div>
        <div className="row">
          <label>File
            <select value={draft.file_id} onChange={(e) => setDraft({ ...draft, file_id: e.target.value })}>
              {docket.files.map((f) => <option key={f.id} value={f.id}>{f.id} {f.homeowner}</option>)}
            </select>
          </label>
          <label>Type
            <select value={draft.kind} onChange={(e) => setDraft({ ...draft, kind: e.target.value as Kind })}>
              <option value="payoff">Mortgage payoff letter</option>
              <option value="insurance">Homeowners insurance</option>
              <option value="tax">Property tax bill</option>
            </select>
          </label>
        </div>
        <label>Document text
          <textarea rows={8} maxLength={4000} value={draft.body} onChange={(e) => setDraft({ ...draft, body: e.target.value })} />
        </label>
        <div className="row">
          <button disabled={!!busy || draft.body.trim().length < 10} onClick={() => { setOpen(draft.file_id); void run("Reading the document", () => call<Docket>("/api/documents", draft)); }}>Read and check</button>
        </div>
      </section>

      <RuleChange key={JSON.stringify(docket.rules)} rules={docket.rules} busy={!!busy}
        onApply={(rules) => run("Applying rules", () => call<Docket>("/api/rules", rules))} />

      <section>
        <h2>History</h2>
        {docket.events.length === 0 && <p>Nothing yet.</p>}
        <ul>{docket.events.map((e) => <li key={e.id}>{e.file_id && <b>{e.file_id} </b>}{e.message}</li>)}</ul>
      </section>
    </main>
  );
}
