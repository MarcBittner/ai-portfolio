import { useCallback, useEffect, useState, type FormEvent } from "react";

type Row = { id: number; license_no: string; holder: string; license_type: string; ce_hours: number; fee_cents: number; status: string; reason: string; last_note: string };
type Money = {
  charges: { license_no: string; holder: string; charges: number; charged_cents: number; fee_cents: number }[];
  calls: { id: number; holder: string; system: string; attempt: number; outcome: string }[];
  chargedTwice: number;
};
type Speed = { version: string; rows: number; statements: number; ms: number };

const TYPES = ["Registered Nurse", "Licensed Practical Nurse", "Emergency Medical Technician", "Food Establishment Inspector"];
const STATUS: Record<string, string> = { received: "Received", needs_fix: "Needs fix", verified: "Checked", approving: "Charging", approved: "Approved" };
const EMPTY = { licenseNo: "", holder: "", licenseType: "", email: "", ceHours: "" };
const SAMPLE = { licenseNo: "RN-130555", holder: "Jordan Okafor", licenseType: "Registered Nurse", email: "jordan.okafor", ceHours: "25" };
const FIELDS: [keyof typeof EMPTY, string][] = [["licenseNo", "License number"], ["holder", "Licensee name"], ["licenseType", "License type"], ["email", "Email"], ["ceHours", "Continuing education hours"]];
const dollars = (cents: number) => `$${(cents / 100).toFixed(2)}`;

async function call(url: string, body?: unknown) {
  const res = await fetch(url, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({ error: "The server did not answer. Try again." }));
  return { ok: res.ok, data };
}

export default function App() {
  const [rows, setRows] = useState<Row[]>([]);
  const [money, setMoney] = useState<Money>({ charges: [], calls: [], chargedTwice: 0 });
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [financeMode, setFinanceMode] = useState("healthy");
  const [handler, setHandler] = useState("after");
  const [form, setForm] = useState(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [speeds, setSpeeds] = useState<Record<string, Speed>>({});

  const load = useCallback(async () => {
    const [queue, recon] = await Promise.all([call("/api/renewals?all=true"), call("/api/reconciliation")]);
    if (!queue.ok || !recon.ok) return setMessage("The server did not answer. Reload the page.");
    setRows((queue.data as Row[]).filter((r) => !r.license_no.startsWith("RN-2")));
    setMoney(recon.data as Money);
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function run(work: () => Promise<string>) {
    setBusy(true);
    try {
      setMessage(await work());
      await load();
    } finally {
      setBusy(false);
    }
  }

  const check = (row: Row) => run(async () => {
    const { ok, data } = await call(`/api/renewals/${row.id}/check`, {});
    if (!ok) return data.error;
    return data.status === "verified" ? `${row.holder}: license checked with the board.` : `${row.holder} needs a fix: ${data.problems.join(". ")}.`;
  });
  const approve = (row: Row) => run(async () => {
    const { ok, data } = await call(`/api/renewals/${row.id}/approve`, { financeMode, handler });
    return ok ? `${row.holder}: renewal approved. See the charges below.` : data.error;
  });
  const reset = () => run(async () => {
    await call("/api/reset", {});
    setForm(EMPTY); setErrors({}); setSpeeds({}); setFinanceMode("healthy"); setHandler("after");
    return "Sample data reset.";
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      const { ok, data } = await call("/api/renewals", form);
      setErrors(data.fields ?? {});
      if (!ok) return data.error;
      setForm(EMPTY);
      return "Renewal received. It is in the queue.";
    });
  };
  const measure = (version: string) => run(async () => {
    const { ok, data } = await call("/api/speed", { version });
    if (!ok) return data.error;
    setSpeeds((s) => ({ ...s, [version]: data as Speed }));
    return `${version === "before" ? "Old" : "New"} query: ${data.statements} SQL statements, ${data.ms} ms.`;
  });

  return (
    <main>
      <header>
        <div>
          <h1>License renewal desk</h1>
          <p>Health license renewals that used to arrive on paper: checked with the licensing board, charged once, and traceable. All data is invented.</p>
        </div>
        <button onClick={reset} disabled={busy}>Reset sample data</button>
      </header>
      <p role="status" className="message">{message}</p>

      <section aria-labelledby="queue-h">
        <h2 id="queue-h">Renewal queue</h2>
        <div className="controls">
          <label>Finance system
            <select value={financeMode} onChange={(e) => setFinanceMode(e.target.value)}>
              <option value="healthy">Working normally</option>
              <option value="reply_lost">Saves the charge, reply is lost</option>
              <option value="down">Down</option>
            </select>
          </label>
          <label>Payment handler
            <select value={handler} onChange={(e) => setHandler(e.target.value)}>
              <option value="after">After the fix</option>
              <option value="before">Before the fix</option>
            </select>
          </label>
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th>License</th><th>Licensee</th><th>Type</th><th>CE hours</th><th>Fee</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>{row.license_no}</td>
                  <td>{row.holder}</td>
                  <td>{row.license_type}</td>
                  <td>{row.ce_hours}</td>
                  <td>{dollars(row.fee_cents)}</td>
                  <td><span className={`tag ${row.status}`}>{STATUS[row.status]}</span><small>{row.reason || row.last_note}</small></td>
                  <td>
                    {(row.status === "received" || row.status === "needs_fix") && <button disabled={busy} onClick={() => check(row)} aria-label={`Check license for ${row.holder}`}>Check license</button>}
                    {row.status === "verified" && <button className="primary" disabled={busy} onClick={() => approve(row)} aria-label={`Approve and charge ${row.holder}`}>Approve and charge</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="money-h">
        <h2 id="money-h">Charges in the finance system</h2>
        <p className={money.chargedTwice ? "alert" : "fine"}>{money.chargedTwice ? `Licensees charged twice: ${money.chargedTwice}` : "No licensee has been charged twice."}</p>
        <div className="scroll">
          <table>
            <thead><tr><th>License</th><th>Licensee</th><th>Fee due</th><th>Charges</th><th>Total charged</th></tr></thead>
            <tbody>
              {money.charges.length === 0 && <tr><td colSpan={5}>Nothing charged yet for the open renewals.</td></tr>}
              {money.charges.map((c) => (
                <tr key={c.license_no} className={c.charges > 1 ? "bad" : ""}><td>{c.license_no}</td><td>{c.holder}</td><td>{dollars(c.fee_cents)}</td><td>{c.charges}</td><td>{dollars(c.charged_cents)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Calls to outside systems</h3>
        <div className="scroll">
          <table>
            <thead><tr><th>Licensee</th><th>System</th><th>Attempt</th><th>Result</th></tr></thead>
            <tbody>
              {money.calls.length === 0 && <tr><td colSpan={4}>No calls yet.</td></tr>}
              {money.calls.map((c) => <tr key={c.id}><td>{c.holder}</td><td>{c.system}</td><td>{c.attempt}</td><td>{c.outcome}</td></tr>)}
            </tbody>
          </table>
        </div>
      </section>

      <div className="two">
        <section aria-labelledby="form-h">
          <h2 id="form-h">New renewal</h2>
          <button type="button" onClick={() => { setForm(SAMPLE); setErrors({}); }}>Fill from a sample paper form</button>
          <form onSubmit={submit} noValidate>
            {FIELDS.map(([name, label]) => (
              <label key={name}>{label}
                {name === "licenseType" ? (
                  <select value={form[name]} aria-invalid={!!errors[name]} onChange={(e) => setForm({ ...form, [name]: e.target.value })}>
                    <option value="">Choose one</option>
                    {TYPES.map((t) => <option key={t}>{t}</option>)}
                  </select>
                ) : (
                  <input value={form[name]} aria-invalid={!!errors[name]} inputMode={name === "ceHours" ? "numeric" : undefined} onChange={(e) => setForm({ ...form, [name]: e.target.value })} />
                )}
                {errors[name] && <span className="error">{errors[name]}</span>}
              </label>
            ))}
            <button className="primary" disabled={busy}>Submit renewal</button>
          </form>
        </section>

        <section aria-labelledby="speed-h">
          <h2 id="speed-h">Slow queue investigation</h2>
          <p>The queue once asked the database for each renewal's history one row at a time. Run both versions against the same records and compare.</p>
          <div className="controls">
            <button disabled={busy} onClick={() => measure("before")}>Measure old query</button>
            <button disabled={busy} onClick={() => measure("after")}>Measure new query</button>
          </div>
          <div className="scroll">
            <table>
              <thead><tr><th>Version</th><th>Rows</th><th>SQL statements</th><th>Time</th></tr></thead>
              <tbody>
                {(["before", "after"] as const).map((v) => (
                  <tr key={v}><td>{v === "before" ? "Old" : "New"}</td><td>{speeds[v]?.rows ?? "–"}</td><td>{speeds[v]?.statements ?? "–"}</td><td>{speeds[v] ? `${speeds[v].ms} ms` : "–"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </main>
  );
}
