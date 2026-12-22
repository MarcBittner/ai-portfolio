import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Desk, Preview, Ticket, TicketStatus } from "../shared/types";
import { api } from "./api";
import "./styles.css";

const STATUS: Record<TicketStatus, [string, string]> = {
  open: ["Broken", "bg-red-100 text-red-800"],
  verified: ["Fix verified", "bg-amber-100 text-amber-800"],
  resolved: ["Resolved", "bg-green-100 text-green-800"],
};

const card = "rounded-lg border border-slate-200 bg-white p-4 min-w-0";
const button = "rounded-md px-3 py-2 text-sm font-medium disabled:opacity-40";
const primary = `${button} bg-indigo-600 text-white`;
const secondary = `${button} border border-slate-300 bg-white`;

function Badge({ status }: { status: TicketStatus }) {
  const [label, classes] = STATUS[status];
  return <span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${classes}`}>{label}</span>;
}

function Result({ preview }: { preview: Preview }) {
  return (
    <div className="mt-3">
      <h4 className="text-xs font-semibold uppercase text-slate-500">What the user sees: {preview.title}</h4>
      {preview.type === "error" && (
        <p className="mt-1 rounded bg-red-50 p-2 font-mono text-sm break-words text-red-800">{preview.message}</p>
      )}
      {preview.type === "badges" && (
        <div className="mt-2 flex flex-wrap gap-2">
          {preview.badges.map((b) => (
            <span key={b.label} className={`rounded px-3 py-1 text-sm ${b.classes}`}>{b.label}</span>
          ))}
        </div>
      )}
      {preview.type === "table" && (
        <div className="mt-1 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>{preview.columns.map((c) => <th key={c} className="border-b px-2 py-1">{c}</th>)}</tr>
            </thead>
            <tbody>
              {preview.rows.map((row, i) => (
                <tr key={i}>{row.map((v, j) => <td key={j} className="border-b px-2 py-1 whitespace-nowrap">{v}</td>)}</tr>
              ))}
            </tbody>
          </table>
          {preview.rows.length === 0 && <p className="p-2 text-sm text-slate-500">No rows.</p>}
        </div>
      )}
    </div>
  );
}

function TicketView({ id, onChange }: { id: string; onChange: () => void }) {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [source, setSource] = useState("");
  const [reply, setReply] = useState("");
  const [addRule, setAddRule] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Ticket>(`/api/tickets/${id}`)
      .then((t) => {
        setTicket(t);
        setSource(t.source);
        setReply(t.sentReply ?? t.draftReply);
      })
      .catch((e: Error) => setError(e.message));
  }, [id]);

  if (!ticket) return <p className={card}>{error || "Loading ticket…"}</p>;
  const resolved = ticket.status === "resolved";
  const stale = source !== ticket.source;

  async function send(action: "run" | "resolve", payload: unknown) {
    setBusy(true);
    setError("");
    try {
      setTicket(await api<Ticket>(`/api/tickets/${id}/${action}`, payload));
      onChange();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4 min-w-0">
      <section className={card}>
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-lg font-semibold">{ticket.subject}</h2>
          <Badge status={ticket.status} />
        </div>
        <p className="text-sm text-slate-500">{ticket.id} · {ticket.customer} · app {ticket.app}</p>
        <p className="mt-2 rounded-md bg-slate-100 p-3 text-sm">“{ticket.message}”</p>
      </section>

      <section className={card}>
        <h3 className="font-semibold">1. What the agent did</h3>
        <ol className="mt-2 space-y-1 text-sm">
          {ticket.trace.map((s, i) => (
            <li key={i} className="flex gap-2">
              <span className="w-14 shrink-0 text-xs font-semibold uppercase text-slate-400">{s.who}</span>
              <span className={`min-w-0 break-words ${s.who === "tool" ? "font-mono text-xs" : ""}`}>{s.text}</span>
            </li>
          ))}
        </ol>
      </section>

      <section className={card}>
        <h3 className="font-semibold">2. Reproduce and fix</h3>
        <label className="mt-2 block font-mono text-xs text-slate-500" htmlFor="source">{ticket.file}</label>
        <textarea
          id="source"
          spellCheck={false}
          className="mt-1 w-full max-w-full rounded-md bg-slate-900 p-3 font-mono text-xs text-slate-100"
          rows={Math.max(5, source.split("\n").length + 1)}
          value={source}
          readOnly={resolved}
          onChange={(e) => setSource(e.target.value)}
        />
        <div className="mt-2 flex flex-wrap gap-2">
          <button className={primary} disabled={busy || resolved} onClick={() => send("run", { source })}>
            {busy ? "Running…" : "Run checks"}
          </button>
          <button className={secondary} disabled={resolved} onClick={() => setSource(ticket.suggestedFix)}>
            Use suggested fix
          </button>
        </div>
        {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
        {ticket.lastRun && (
          <div className={stale ? "opacity-50" : ""}>
            {stale && <p className="mt-2 text-sm text-amber-700">The file changed. Run checks again.</p>}
            <ul className="mt-3 space-y-1 text-sm">
              {ticket.lastRun.checks.map((c) => (
                <li key={c.name} className={c.pass ? "text-green-800" : "text-red-800"}>
                  <b>{c.pass ? "PASS" : "FAIL"}</b> {c.name}
                  <span className="block break-words text-slate-500">{c.detail}</span>
                </li>
              ))}
            </ul>
            <Result preview={ticket.lastRun.preview} />
          </div>
        )}
      </section>

      <section className={card}>
        <h3 className="font-semibold">3. Answer the user and teach the agent</h3>
        {ticket.status === "open" ? (
          <p className="mt-1 text-sm text-slate-500">Opens when every check passes.</p>
        ) : (
          <>
            <p className="mt-1 text-sm"><b>Root cause:</b> {ticket.rootCause}</p>
            <label className="mt-2 block text-sm font-medium" htmlFor="reply">Reply to {ticket.customer}</label>
            <textarea
              id="reply"
              rows={5}
              className="mt-1 w-full max-w-full rounded-md border border-slate-300 p-2 text-sm"
              value={reply}
              readOnly={resolved}
              onChange={(e) => setReply(e.target.value)}
            />
            <label className="mt-2 flex gap-2 text-sm">
              <input type="checkbox" checked={addRule} disabled={resolved} onChange={(e) => setAddRule(e.target.checked)} />
              <span>Add to the agent's system prompt: <i>{ticket.rule}</i></span>
            </label>
            <button
              className={`${primary} mt-2`}
              disabled={busy || resolved || stale}
              onClick={() => send("resolve", { reply, addRule })}
            >
              {resolved ? "Sent" : "Send reply and resolve"}
            </button>
          </>
        )}
      </section>
    </div>
  );
}

function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [selected, setSelected] = useState("T-1041");
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api<Desk>("/api/desk").then(setDesk).catch((e: Error) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function reset() {
    setDesk(await api<Desk>("/api/reset", {}));
    setSelected("T-1041");
    setVersion((v) => v + 1);
  }

  if (!desk) return <p className="p-4">{error || "Loading…"}</p>;
  const done = desk.tickets.filter((t) => t.status === "resolved").length;

  return (
    <div className="mx-auto max-w-6xl p-3 sm:p-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold">App builder support desk</h1>
          <p className="max-w-2xl text-sm text-slate-600">
            A user's AI-built app is broken. See what the agent did, reproduce the fault against real SQL, ship a
            checked fix, reply, and tighten the agent's prompt so it does not happen again.
          </p>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <span>{done} of {desk.tickets.length} resolved</span>
          <button className={secondary} onClick={reset}>Reset desk</button>
        </div>
      </header>

      <div className="mt-4 grid gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
        <aside className="min-w-0 space-y-4">
          <ul className="space-y-2">
            {desk.tickets.map((t) => (
              <li key={t.id}>
                <button
                  onClick={() => setSelected(t.id)}
                  aria-current={t.id === selected}
                  className={`${card} w-full text-left ${t.id === selected ? "ring-2 ring-indigo-500" : ""}`}
                >
                  <span className="block text-sm font-medium">{t.subject}</span>
                  <span className="mt-1 flex flex-wrap items-center justify-between gap-1 text-xs text-slate-500">
                    {t.id} · {t.kind} <Badge status={t.status} />
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <section className={card}>
            <h2 className="font-semibold">Builder agent system prompt</h2>
            <ul className="mt-2 space-y-2 text-sm">
              {desk.basePrompt.map((line) => <li key={line}>{line}</li>)}
              {desk.rules.map((r) => (
                <li key={r.ticketId} className="rounded bg-green-50 p-2">
                  {r.text}
                  <span className="block text-xs text-slate-500">From {r.ticketId}, {r.guardedBy}</span>
                </li>
              ))}
            </ul>
          </section>
        </aside>
        <main className="min-w-0">
          <TicketView key={`${selected}-${version}`} id={selected} onChange={load} />
        </main>
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
