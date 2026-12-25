"use client";
import { FormEvent, useCallback, useEffect, useState } from "react";

type Step = { state: string; ref?: string; note?: string };
type Contract = { _id: string; cfaRef: string; apprentice: string; employer: string; diploma: string; amountCents: number; handler: string; status: string; steps: Record<string, Step>; log: { at: string; request: string; event: string }[] };
type Alert = { kind: string; cfaRef: string; contractId: string; detail: string; resumable: boolean };
type Run = { contracts: number; envelopes: number; funderFiles: number; invoices: number; ok: boolean; answers: number[] };
type Case = { id: string; title: string; comment: string; v1?: Run; v2?: Run };

const STEPS = ["convention", "signature", "funding", "billing"];
const FAULT_LABELS: Record<string, string> = {
  none: "Nothing goes wrong",
  "signature-reply-lost": "Signature service reply is lost",
  "funder-unavailable": "Funder (OPCO) is unavailable",
  "crash-after-funder": "Our process stops after the funder call",
  twice: "Request is sent twice at once",
};
const euros = (c: number) => (c / 100).toLocaleString("fr-FR", { style: "currency", currency: "EUR" });

function visitor() {
  let v = localStorage.getItem("visitor");
  if (!v) { v = crypto.randomUUID(); localStorage.setItem("visitor", v); }
  return v;
}

async function api(path: string, method = "GET", body?: unknown, headers: Record<string, string> = {}) {
  const r = await fetch(path, {
    method, cache: "no-store",
    headers: { "x-visitor": visitor(), ...(body ? { "content-type": "application/json" } : {}), ...headers },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await r.json().catch(() => ({ message: "No readable answer. Try again in a moment." }));
  return { status: r.status, data };
}

export default function Page() {
  const [tab, setTab] = useState("contracts");
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [cases, setCases] = useState<Case[]>([]);
  const [open, setOpen] = useState("");
  const [say, setSay] = useState("");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ cfaRef: "CFA-2026-0500", apprentice: "Noah Girard", employer: "Garage Sillon", diploma: "Bac pro Maintenance", funder: "OPCO Exemple", amountEuros: "8333.33", startDate: "2026-10-05", fault: "signature-reply-lost", handler: "v2" });
  const [lastKey, setLastKey] = useState("");

  const load = useCallback(async () => {
    const list = await api("/api/contracts");
    if (list.status !== 200) return setSay(list.data.message);
    setContracts(list.data);
    const w = await api("/api/watch");
    if (w.status === 200) setAlerts(w.data);
  }, []);

  useEffect(() => {
    load();
    api("/api/cases").then((r) => { if (r.status === 200) setCases(r.data); });
  }, [load]);

  async function act(fn: () => Promise<void>) {
    setBusy(true);
    try { await fn(); } catch { setSay("The server did not answer. Try again in a moment."); }
    setBusy(false);
  }

  const post = (key: string) => api("/api/contracts", "POST", { ...form, fault: form.fault === "twice" ? "none" : form.fault }, { "idempotency-key": key });

  function send(e: FormEvent) {
    e.preventDefault();
    act(async () => {
      const key = `${form.cfaRef}-${crypto.randomUUID().slice(0, 8)}`;
      setLastKey(key);
      const answers = form.fault === "twice" ? await Promise.all([post(key), post(key)]) : [await post(key)];
      setSay(answers.map((a) => `HTTP ${a.status}: ${a.data.message}`).join(" · "));
      if (answers[0].data.id) setOpen(answers[0].data.id);
      await load();
    });
  }

  function resend() {
    act(async () => {
      const a = await post(lastKey);
      setSay(`Sent again with the same key. HTTP ${a.status}: ${a.data.message}`);
      if (a.data.id) setOpen(a.data.id);
      await load();
    });
  }

  function resume(id: string) {
    act(async () => {
      const a = await api(`/api/contracts/${id}/resume`, "POST");
      setSay(`Resume ${id}. HTTP ${a.status}: ${a.data.message}`);
      setOpen(id);
      await load();
    });
  }

  const chosen = contracts.find((c) => c._id === open) ?? contracts.find((c) => c.status !== "filed" && c.handler === "v2") ?? contracts[0];
  const field = (k: keyof typeof form, label: string, type = "text") => (
    <label>{label}<input type={type} step="0.01" value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} /></label>
  );

  return (
    <main>
      <h1>A contrat d&apos;apprentissage is filed in four calls. What happens when one fails halfway?</h1>
      <p className="mute">The training centre (CFA) sends contracts by API. Each one needs a convention, a signature, a file at the funder (OPCO) and a billing schedule. All names and amounts are invented.</p>
      <nav>
        {[["contracts", "Contracts"], ["watch", `Production watch (${alerts.length})`], ["review", "PR review: v1 against v2"]].map(([id, label]) => (
          <button key={id} className={tab === id ? "on" : ""} onClick={() => { setTab(id); setSay(""); }}>{label}</button>
        ))}
        <button disabled={busy} onClick={() => act(async () => { await api("/api/reset", "POST"); setOpen(""); setSay("Demo data reset."); await load(); })}>Reset demo data</button>
      </nav>

      {tab === "contracts" && <>
        <section>
          <h2>Send a contract, as the CFA software would</h2>
          <form onSubmit={send}>
            {field("cfaRef", "CFA reference")}
            {field("apprentice", "Apprentice")}
            {field("employer", "Employer")}
            {field("diploma", "Diploma")}
            {field("amountEuros", "Funding (EUR)", "number")}
            {field("startDate", "Start date", "date")}
            <label>What goes wrong<select value={form.fault} onChange={(e) => setForm({ ...form, fault: e.target.value })}>{Object.entries(FAULT_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
            <label>Handler<select value={form.handler} onChange={(e) => setForm({ ...form, handler: e.target.value })}><option value="v2">v2, resumable</option><option value="v1">v1, first version</option></select></label>
            <button className="main" disabled={busy}>Send contract</button>
            <button type="button" disabled={busy || !lastKey} onClick={resend}>Send again, same key</button>
          </form>
          {say && <p className="say" role="status">{say}</p>}
        </section>
        <section>
          <h2>Contracts received</h2>
          <div className="scroll"><table>
            <thead><tr><th>Contract</th><th>Apprentice</th><th>Funding</th><th>Handler</th>{STEPS.map((s) => <th key={s}>{s}</th>)}<th>Status</th></tr></thead>
            <tbody>{contracts.map((c) => (
              <tr key={c._id} className={`pick ${chosen?._id === c._id ? "sel" : ""}`} onClick={() => setOpen(c._id)}>
                <td><button onClick={() => setOpen(c._id)}>{c.cfaRef}</button></td><td>{c.apprentice}</td><td>{euros(c.amountCents)}</td><td>{c.handler}</td>
                {STEPS.map((s) => <td key={s}><span className={`pill ${c.steps[s].state}`}>{c.steps[s].state}</span></td>)}
                <td><span className={`pill ${c.status}`}>{c.status}</span></td>
              </tr>
            ))}</tbody>
          </table></div>
        </section>
        {chosen && <section>
          <h2>{chosen.cfaRef} · {chosen._id}</h2>
          <p className="mute">{chosen.apprentice}, {chosen.diploma}, at {chosen.employer}</p>
          {chosen.status !== "filed" && chosen.handler === "v2" && <p><button className="main" disabled={busy} onClick={() => resume(chosen._id)}>Resume filing</button></p>}
          {chosen.handler === "v1"
            ? <p>Version 1 saves once, at the end. When a call fails there is no record of what already happened, so it cannot be resumed.</p>
            : <div className="scroll"><table><thead><tr><th>Time</th><th>Request</th><th>Event</th></tr></thead>
              <tbody>{chosen.log.map((l, i) => <tr key={i}><td>{new Date(l.at).toLocaleTimeString("en-GB")}</td><td><code>{l.request}</code></td><td>{l.event}</td></tr>)}</tbody></table></div>}
        </section>}
      </>}

      {tab === "watch" && <section>
        <h2>Found by comparing our records with the partners&apos;</h2>
        <p className="mute">Stopped contracts, partner records we never saved, and duplicates, before a training centre has to phone.</p>
        {say && <p className="say" role="status">{say}</p>}
        <div className="scroll"><table>
          <thead><tr><th>Problem</th><th>Contract</th><th>What is wrong</th><th>Action</th></tr></thead>
          <tbody>{alerts.map((a, i) => (
            <tr key={i}><td><span className={`pill ${a.kind}`}>{a.kind}</span></td><td>{a.cfaRef}</td><td>{a.detail}</td>
              <td>{a.resumable ? <button disabled={busy} onClick={() => resume(a.contractId)}>Resume</button> : <span className="mute">needs a person</span>}</td></tr>
          ))}</tbody>
        </table></div>
        {!alerts.length && <p>Nothing to fix.</p>}
      </section>}

      {tab === "review" && <section>
        <h2>The review comments, run as tests against both versions</h2>
        <p className="mute">The client sends again once when it gets no success. A pass means exactly one contract, one signature envelope, one funder file and three invoice lines.</p>
        <p><button className="main" disabled={busy} onClick={() => act(async () => { const r = await api("/api/review", "POST"); if (r.status === 201) { setCases(r.data); setSay(""); } else setSay(r.data.message); })}>Run the edge cases</button></p>
        {say && <p className="say" role="status">{say}</p>}
        <div className="scroll"><table>
          <thead><tr><th>Edge case</th><th>Review comment</th><th>v1: first version</th><th>v2: after review</th></tr></thead>
          <tbody>{cases.map((c) => (
            <tr key={c.id}><td><b>{c.title}</b></td><td>{c.comment}</td>
              {[c.v1, c.v2].map((r, i) => <td key={i}>{r ? <><span className={`pill ${r.ok ? "pass" : "fail"}`}>{r.ok ? "pass" : "fail"}</span><br />contracts {r.contracts} · envelopes {r.envelopes} · funder files {r.funderFiles} · invoice lines {r.invoices}<br /><span className="mute">HTTP {r.answers.join(" then ")}</span></> : <span className="mute">not run</span>}</td>)}
            </tr>
          ))}</tbody>
        </table></div>
      </section>}
    </main>
  );
}
