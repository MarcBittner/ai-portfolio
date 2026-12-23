import { useCallback, useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import type { NewRequest, RequestType, View } from "../src/types";
import "./styles.css";

const TABS = ["Requests", "Flow runs", "Dashboard", "Permissions"] as const;
type Tab = (typeof TABS)[number];
type Item = View["requests"][number];

const EXAMPLE: NewRequest = {
  type: "Policy exception",
  title: "Allow an old VPN client for one vendor",
  system: "Remote access VPN",
  sensitivity: "Restricted",
  severity: "Medium",
  days: 45,
  justification: "The vendor cannot upgrade until next month and must keep supporting us.",
};

const when = (t: number) => new Date(t).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });

function App() {
  const [as, setAs] = useState("maya");
  const [tab, setTab] = useState<Tab>("Requests");
  const [view, setView] = useState<View | null>(null);
  const [error, setError] = useState("");

  const call = useCallback(
    async (path: string, body?: unknown): Promise<boolean> => {
      try {
        const res = await fetch(`${path}?as=${as}`, body === undefined ? undefined : { method: "POST", body: JSON.stringify(body) });
        const data = await res.json();
        if (!res.ok) {
          setError(data.error);
          return false;
        }
        setError("");
        setView(data);
        return true;
      } catch {
        setError("The server did not answer. Try again in a moment.");
        return false;
      }
    },
    [as],
  );

  useEffect(() => {
    void call("/api/view");
  }, [call]);

  if (!view) return <main>{error || "Loading..."}</main>;
  const security = view.runs !== null;

  return (
    <>
      <header>
        <h1>Security requests and approvals</h1>
        <p>Exceptions, access and incidents in one SharePoint-style list, routed by a flow, with role-based access. All data is invented.</p>
        <div className="bar">
          <label>
            Signed in as{" "}
            <select aria-label="Signed in as" value={as} onChange={(e) => setAs(e.target.value)}>
              {view.people.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <span className="chip">Group: {view.me.group}</span>
          <button onClick={() => call("/api/clock", { hours: 24 })}>Move 24 hours forward</button>
          <button onClick={() => call("/api/reset", {})}>Reset demo data</button>
        </div>
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </nav>
      <main>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {tab === "Requests" && <Requests view={view} call={call} />}
        {tab === "Flow runs" && (security ? <Runs view={view} call={call} /> : <p>Only the security team can open the flow run log. Sign in as Priya or Lena.</p>)}
        {tab === "Dashboard" && <Dashboard view={view} />}
        {tab === "Permissions" && <Permissions />}
      </main>
    </>
  );
}

type Call = (path: string, body?: unknown) => Promise<boolean>;

function Requests({ view, call }: { view: View; call: Call }) {
  const [form, setForm] = useState<NewRequest>({ ...EXAMPLE, title: "", system: "", justification: "" });
  const [open, setOpen] = useState<string | null>(null);
  const set = <K extends keyof NewRequest>(k: K, v: NewRequest[K]) => setForm((f) => ({ ...f, [k]: v }));
  const canAdd = view.me.group === "Requesters" || view.me.group === "Cyber Analysts";
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (await call("/api/requests", form)) setForm((f) => ({ ...f, title: "", system: "", justification: "" }));
  };

  return (
    <div className="split">
      {canAdd && (
        <form onSubmit={submit} className="card">
          <h2>New request</h2>
          <button type="button" className="link" onClick={() => setForm(EXAMPLE)}>
            Fill an example
          </button>
          <label>
            Request type
            <select value={form.type} onChange={(e) => set("type", e.target.value as RequestType)}>
              <option>Policy exception</option>
              <option>Access request</option>
              <option>Incident report</option>
            </select>
          </label>
          <label>
            Title
            <input value={form.title} onChange={(e) => set("title", e.target.value)} />
          </label>
          <label>
            System
            <input value={form.system} onChange={(e) => set("system", e.target.value)} />
          </label>
          <label>
            Data sensitivity
            <select value={form.sensitivity} onChange={(e) => set("sensitivity", e.target.value as NewRequest["sensitivity"])}>
              <option>Internal</option>
              <option>Confidential</option>
              <option>Restricted</option>
            </select>
          </label>
          {form.type === "Incident report" ? (
            <label>
              Severity
              <select value={form.severity} onChange={(e) => set("severity", e.target.value as NewRequest["severity"])}>
                <option>Low</option>
                <option>Medium</option>
                <option>High</option>
              </select>
            </label>
          ) : (
            <label>
              Days needed
              <input type="number" min={1} max={180} value={form.days} onChange={(e) => set("days", Number(e.target.value))} />
            </label>
          )}
          <label>
            Justification
            <textarea rows={3} value={form.justification} onChange={(e) => set("justification", e.target.value)} />
          </label>
          <button type="submit" className="primary">
            Submit request
          </button>
        </form>
      )}
      <section className="card grow">
        <h2>Security Requests ({view.requests.length})</h2>
        <p className="muted">You only see the items your group is allowed to read.</p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Request</th>
                <th>Status</th>
                <th>Due</th>
                <th>Decision</th>
              </tr>
            </thead>
            <tbody>
              {view.requests.map((r) => (
                <Row key={r.id} r={r} now={view.now} call={call} open={open === r.id} toggle={() => setOpen(open === r.id ? null : r.id)} />
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function Row({ r, now, call, open, toggle }: { r: Item; now: number; call: Call; open: boolean; toggle: () => void }) {
  const waiting = r.status.startsWith("Waiting");
  return (
    <>
      <tr>
        <td>
          <button className="link" onClick={toggle} aria-expanded={open}>
            {r.id}
          </button>
        </td>
        <td>
          {r.title}
          <div className="muted">
            {r.type} · {r.system} · {r.sensitivity}
            {r.highRisk && <span className="chip red">High risk</span>}
          </div>
        </td>
        <td>
          <span className={`chip s-${r.status.split(" ")[0]}`}>{r.status}</span>
          {r.escalated && waiting && <span className="chip red">Escalated</span>}
        </td>
        <td className={waiting && r.dueAt < now ? "late" : ""}>{waiting ? when(r.dueAt) : ""}</td>
        <td className="actions">
          {r.actions.length > 0 && (
            <>
              <button onClick={() => call(`/api/requests/${r.id}/decision`, { approve: true })}>Approve</button>
              <button onClick={() => call(`/api/requests/${r.id}/decision`, { approve: false })}>Reject</button>
            </>
          )}
        </td>
      </tr>
      {open && (
        <tr className="detail">
          <td colSpan={5}>
            <p>
              <b>Justification:</b> {r.justification ?? "Hidden from your group."}
            </p>
            {r.ticketId && (
              <p>
                <b>Ticket:</b> {r.ticketId}
                {r.expiresAt ? ` · approval ends ${when(r.expiresAt)}` : ""}
              </p>
            )}
            <ul>
              {r.history.map((h, i) => (
                <li key={i}>
                  {when(h.at)} · {h.who} · {h.what}
                </li>
              ))}
            </ul>
          </td>
        </tr>
      )}
    </>
  );
}

function Runs({ view, call }: { view: View; call: Call }) {
  return (
    <>
      <section className="card">
        <h2>Route a security request</h2>
        <label className="check">
          <input type="checkbox" checked={view.ticketingDown} onChange={(e) => call("/api/ticketing", { down: e.target.checked })} />
          Ticketing system is down
        </label>
        {view.alerts!.length > 0 && (
          <ul className="alerts">
            {view.alerts!.slice(0, 3).map((a, i) => (
              <li key={i}>
                Security channel, {when(a.at)}: {a.text}
              </li>
            ))}
          </ul>
        )}
        <p className="muted">
          <a href="/api/flow">Flow definition (JSON)</a> · <a href="/api/lists">List schema (JSON)</a>
        </p>
      </section>
      <section className="card">
        <h2>Run history</h2>
        {view.runs!.slice(0, 8).map((run) => (
          <div key={run.id} className={`run ${run.status}`}>
            <b>
              {run.id} · {run.requestId} · {run.status}
            </b>
            {run.status === "Failed" && <button onClick={() => call(`/api/runs/${run.id}/resubmit`, {})}>Resubmit</button>}
            <ol>
              {run.steps.map((s) => (
                <li key={s.name} className={s.ok ? "" : "bad"}>
                  {s.name}: {s.detail}
                </li>
              ))}
            </ol>
          </div>
        ))}
      </section>
      <section className="card">
        <h2>What left for the ticketing system</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Payload sent</th>
              </tr>
            </thead>
            <tbody>
              {view.tickets!.slice(0, 6).map((t) => (
                <tr key={t.id}>
                  <td>{t.id}</td>
                  <td>
                    <code>{JSON.stringify(t.payload)}</code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

const SERIES: [RequestType, string][] = [
  ["Policy exception", "#0f6cbd"],
  ["Access request", "#107c10"],
  ["Incident report", "#c50f1f"],
];

function Dashboard({ view }: { view: View }) {
  const max = Math.max(1, ...view.trend.map((w) => SERIES.reduce((s, [k]) => s + w.counts[k], 0)));
  return (
    <>
      <p className="muted">
        Row-level security: these numbers cover only the {view.requests.length} requests {view.me.name} may read.
      </p>
      <div className="tiles">
        {view.measures.map((m) => (
          <div className="card tile" key={m.name}>
            <div className="value">{m.value}</div>
            <div>{m.name}</div>
            <details>
              <summary>DAX</summary>
              <code>{m.dax}</code>
            </details>
          </div>
        ))}
      </div>
      <section className="card">
        <h2>Requests by week</h2>
        <div className="chart">
          {view.trend.map((w) => (
            <div className="col" key={w.week}>
              <div className="stack">
                {SERIES.map(([k, color]) => (
                  <div key={k} title={`${k}: ${w.counts[k]}`} style={{ height: `${(w.counts[k] / max) * 100}%`, background: color }} />
                ))}
              </div>
              <span>{w.week}</span>
            </div>
          ))}
        </div>
        <p className="legend">
          {SERIES.map(([k, color]) => (
            <span key={k}>
              <i style={{ background: color }} />
              {k}
            </span>
          ))}
        </p>
      </section>
    </>
  );
}

function Permissions() {
  const [lists, setLists] = useState<{ title: string; itemLevel: string; groups: Record<string, string> }[]>([]);
  useEffect(() => {
    void fetch("/api/lists")
      .then((r) => r.json())
      .then(setLists);
  }, []);
  const groups = lists[0] ? Object.keys(lists[0].groups) : [];
  return (
    <section className="card">
      <h2>Who can do what</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>List</th>
              {groups.map((g) => (
                <th key={g}>{g}</th>
              ))}
              <th>Item rule</th>
            </tr>
          </thead>
          <tbody>
            {lists.map((l) => (
              <tr key={l.title}>
                <td>{l.title}</td>
                {groups.map((g) => (
                  <td key={g}>{l.groups[g]}</td>
                ))}
                <td>{l.itemLevel}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>Nobody can approve their own request. High risk requests need an analyst and then the CISO.</p>
    </section>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
