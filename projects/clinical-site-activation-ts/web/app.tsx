import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

const ITEMS = ["contract_signed", "irb_approved", "staff_trained", "equipment_ready"] as const;
const NEXT: Record<string, string | undefined> = { planned: "contracting", contracting: "irb_review", irb_review: "training", training: "active", active: "paused", paused: "active" };

interface Site {
  id: number; name: string; region: string; kind: string; status: string; capacity_per_day: number; version: number
  checklist: Record<string, boolean>; load?: { day: string; booked: number }[]
}
interface Ops {
  version: string; uptime_s: number
  db: { ok: boolean; ping_ms: number; migrations_applied: { version: number; name: string }[]; migrations_known: number }
  sites_by_status: { status: string; n: number }[]; routes: { route: string; count: number; p50_ms: number; p95_ms: number }[]
}
interface Note { kind: "ok" | "err"; text: string; code?: string }

async function api<T>(role: string, method: string, path: string, body?: unknown, extra: Record<string, string> = {}): Promise<T> {
  const r = await fetch(path, {
    method,
    headers: { authorization: `Bearer demo-${role}`, ...(body ? { "content-type": "application/json" } : {}), ...extra },
    body: body ? JSON.stringify(body) : undefined,
  });
  const j = await r.json();
  if (!r.ok) throw Object.assign(new Error(j.error.message), { code: j.error.code as string });
  return j as T;
}

const day = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10);
const label = (s: string) => s.replace("_", " ");

function App() {
  const [tab, setTab] = useState<"sites" | "book" | "ops">("sites");
  const [role, setRole] = useState("coordinator");
  const [filter, setFilter] = useState("");
  const [sites, setSites] = useState<Site[]>([]);
  const [next, setNext] = useState<number | null>(null);
  const [note, setNote] = useState<Note | null>(null);
  const [ops, setOps] = useState<Ops | null>(null);
  const [audit, setAudit] = useState<{ id: number; actor: string; action: string; site_id: number | null; detail: unknown }[]>([]);

  const load = useCallback(async (cursor?: number) => {
    const q = new URLSearchParams({ limit: "8" });
    if (filter) q.set("status", filter);
    if (cursor) q.set("cursor", String(cursor));
    const r = await api<{ items: Site[]; next_cursor: number | null }>(role, "GET", `/api/sites?${q}`);
    setSites((s) => (cursor ? [...s, ...r.items] : r.items));
    setNext(r.next_cursor);
  }, [role, filter]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    if (tab !== "ops") return;
    void api<Ops>(role, "GET", "/api/ops").then(setOps);
    void api<{ items: typeof audit }>(role, "GET", "/api/audit?limit=8").then((r) => setAudit(r.items));
  }, [tab, role, note]);

  const refreshOne = async (id: number) => {
    const s = await api<Site>(role, "GET", `/api/sites/${id}`);
    setSites((all) => all.map((x) => (x.id === id ? s : x)));
  };

  const act = async (fn: () => Promise<string>, id?: number) => {
    try {
      setNote({ kind: "ok", text: await fn() });
    } catch (e) {
      const err = e as Error & { code?: string };
      setNote({ kind: "err", text: err.message, code: err.code });
      if (id && err.code === "version_conflict") await refreshOne(id);
    }
  };

  const move = (s: Site) => act(async () => {
    const to = NEXT[s.status]!;
    const r = await api<Site>(role, "POST", `/api/sites/${s.id}/transition`, { to }, { "if-match": String(s.version) });
    setSites((all) => all.map((x) => (x.id === s.id ? r : x)));
    return `${s.name} is now ${label(r.status)}.`;
  }, s.id);

  const tick = (s: Site, item: string, done: boolean) => act(async () => {
    const r = await api<Site>(role, "POST", `/api/sites/${s.id}/checklist`, { item, done }, { "if-match": String(s.version) });
    setSites((all) => all.map((x) => (x.id === s.id ? r : x)));
    return `${label(item)} ${done ? "done" : "cleared"} for ${s.name}.`;
  }, s.id);

  const bumpElsewhere = (s: Site) => act(async () => {
    const r = await api<Site>("coordinator", "POST", `/api/sites/${s.id}/checklist`, { item: "equipment_ready", done: !!s.checklist.equipment_ready }, { "if-match": String(s.version) });
    return `A second coordinator touched ${s.name} (now version ${r.version}). Your copy is stale: try your next change.`;
  }, s.id);

  const [form, setForm] = useState({ site_id: "", day: day(1), ref: "P-1042", key: "" });
  const [log, setLog] = useState<string[]>([]);
  const book = (key: string) => act(async () => {
    const r = await api<{ visit: { id: number }; replayed: boolean }>(role, "POST", "/api/visits", { site_id: Number(form.site_id), day: form.day, participant_ref: form.ref }, { "idempotency-key": key });
    const line = `${r.replayed ? "200 replayed" : "201 created"}: visit ${r.visit.id}, key ${key}`;
    setLog((l) => [line, ...l].slice(0, 6));
    return line;
  });

  return (
    <>
      <div className="row sp">
        <div className="tabs">
          {(["sites", "book", "ops"] as const).map((t) => (
            <button key={t} className={tab === t ? "on" : ""} onClick={() => setTab(t)}>{t === "sites" ? "Site pipeline" : t === "book" ? "Book a visit" : "Operations"}</button>
          ))}
        </div>
        <label className="dim">Signed in as <select value={role} onChange={(e) => setRole(e.target.value)}><option value="coordinator">coordinator</option><option value="viewer">viewer (read only)</option></select></label>
      </div>
      {note && <div className={`msg ${note.kind}`} role="status">{note.code && <b>{note.code}: </b>}{note.text}</div>}

      {tab === "sites" && (
        <div className="card">
          <div className="row sp">
            <b>Sites in the study</b>
            <label className="dim">Show <select value={filter} onChange={(e) => setFilter(e.target.value)}><option value="">all</option>{["planned", "contracting", "irb_review", "training", "active", "paused"].map((s) => <option key={s} value={s}>{label(s)}</option>)}</select></label>
          </div>
          <table>
            <thead><tr><th>#</th><th>Site</th><th>Status</th><th>Readiness checklist</th><th>Move</th></tr></thead>
            <tbody>
              {sites.map((s) => (
                <tr key={s.id}>
                  <td>{s.id}</td>
                  <td>{s.name}<div className="dim">{s.kind}, {s.capacity_per_day}/day, v{s.version}</div></td>
                  <td><span className={`pill ${s.status}`}>{label(s.status)}</span></td>
                  <td>{ITEMS.map((i) => <label key={i} className="chk"><input type="checkbox" checked={s.checklist[i]} onChange={(e) => tick(s, i, e.target.checked)} />{label(i)}</label>)}</td>
                  <td className="row">
                    <button className="b" onClick={() => move(s)} disabled={!NEXT[s.status]}>{NEXT[s.status] ? `→ ${label(NEXT[s.status]!)}` : "—"}</button>
                    <button className="b alt" title="Simulate a second coordinator editing this site" onClick={() => bumpElsewhere(s)}>edit from another tab</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {next && <button className="b alt" onClick={() => load(next)}>Load more</button>}
        </div>
      )}

      {tab === "book" && (
        <div className="card">
          <b>Book a screening visit</b>
          <p className="dim">The booking runs in one database transaction that locks the site row, checks the site is active and the day has room, and honours the Idempotency-Key so a retried request cannot double-book.</p>
          <div className="row">
            <label>Site #<input style={{ width: 70 }} value={form.site_id} onChange={(e) => setForm({ ...form, site_id: e.target.value })} placeholder="1" /></label>
            <label>Day<input value={form.day} onChange={(e) => setForm({ ...form, day: e.target.value })} /></label>
            <label>Participant<input value={form.ref} onChange={(e) => setForm({ ...form, ref: e.target.value })} /></label>
            <label>Idempotency-Key<input value={form.key} onChange={(e) => setForm({ ...form, key: e.target.value })} placeholder="any unique text" /></label>
            <button className="b" onClick={() => book(form.key || `k-${Date.now()}`)}>Book visit</button>
          </div>
          <p className="dim">Try: an active site (1, 2, 7) books; a planned or training site is refused; the same key twice replays instead of duplicating; fill a site's day to see 409 day_full.</p>
          <pre>{log.join("\n") || "no bookings yet"}</pre>
        </div>
      )}

      {tab === "ops" && ops && (
        <>
          <div className="card">
            <b>Service health</b>
            <p>Build <code>{ops.version}</code>, up {ops.uptime_s}s. Database {ops.db.ok ? "answers" : "DOWN"} in {ops.db.ping_ms} ms; migrations applied {ops.db.migrations_applied.length} of {ops.db.migrations_known} ({ops.db.migrations_applied.map((m) => m.name).join(", ")}).</p>
            <p className="dim">Sites by status: {ops.sites_by_status.map((s) => `${label(s.status)} ${s.n}`).join(" · ")}. <code>/health</code> and <code>/ready</code> are the load balancer probes.</p>
          </div>
          <div className="card">
            <b>Latency by route (last 500 calls)</b>
            <table><thead><tr><th>Route</th><th>Calls</th><th>p50 ms</th><th>p95 ms</th></tr></thead>
              <tbody>{ops.routes.map((r) => <tr key={r.route}><td><code>{r.route}</code></td><td>{r.count}</td><td>{r.p50_ms}</td><td>{r.p95_ms}</td></tr>)}</tbody></table>
          </div>
          <div className="card">
            <b>Audit trail</b>
            <table><tbody>{audit.map((a) => <tr key={a.id}><td>{a.id}</td><td>{a.actor}</td><td><code>{a.action}</code></td><td>site {a.site_id ?? "-"}</td><td><code>{JSON.stringify(a.detail)}</code></td></tr>)}</tbody></table>
          </div>
        </>
      )}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
