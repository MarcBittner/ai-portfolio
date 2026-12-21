import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Badge, Button, Card, Field, Notice } from "./ui";

type Status = "submitted" | "in_review" | "needs_security" | "approved" | "rejected";
interface Case { id: string; kind: string; employee: string; amount: number; note: string; status: Status; createdBy: string; history: { by: string; to: Status; why: string }[] }
interface Trace { at: number; method: string; path: string; status: number; ms: number; user: string; note?: string }
interface Meta { kinds: Record<string, string>; securityLimit: number }
interface User { id: string; name: string }

const tone = (s: Status) => (s === "approved" ? "ok" : s === "rejected" ? "bad" : s === "needs_security" ? "warn" : "info");
const NEXT: Record<Status, Status[]> = { submitted: ["in_review", "rejected"], in_review: ["approved", "needs_security", "rejected"], needs_security: ["approved", "rejected"], approved: [], rejected: [] };

function App() {
  const [users, setUsers] = useState<User[]>([]);
  const [token, setToken] = useState("");
  const [me, setMe] = useState("");
  const [meta, setMeta] = useState<Meta>();
  const [cases, setCases] = useState<Case[]>([]);
  const [trace, setTrace] = useState<Trace[]>([]);
  const [filter, setFilter] = useState("");
  const [msg, setMsg] = useState<{ kind: "error" | "info"; text: string }>();
  const [form, setForm] = useState({ kind: "pay_correction", employee: "E1500", amount: "120", note: "" });
  const [key, setKey] = useState(() => crypto.randomUUID());
  const [step, setStep] = useState(0);

  const api = useCallback(async (method: string, path: string, body?: unknown, extra: Record<string, string> = {}) => {
    const r = await fetch(path, { method, headers: { "content-type": "application/json", ...(token ? { authorization: `Bearer ${token}` } : {}), ...extra }, body: body === undefined ? undefined : JSON.stringify(body) });
    const data = await r.json();
    return { status: r.status, data };
  }, [token]);

  const refresh = useCallback(async () => {
    if (!token) return;
    const [c, t] = await Promise.all([api("GET", `/api/cases${filter ? `?status=${filter}` : ""}`), api("GET", "/api/trace")]);
    if (c.status === 200) setCases(c.data);
    if (t.status === 200) setTrace(t.data);
  }, [api, filter, token]);

  useEffect(() => { fetch("/api/users").then((r) => r.json()).then(setUsers).catch(() => setMsg({ kind: "error", text: "Could not load the sign-in list." })); }, []);
  useEffect(() => { refresh(); }, [refresh]);

  async function signIn(id: string) {
    const r = await fetch("/api/token", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ user: id }) });
    const d = await r.json();
    setToken(d.token); setMe(id); setMsg({ kind: "info", text: `Signed in as ${d.user.name}. Token lasts ${d.expiresInSec / 60} minutes.` });
    const m = await fetch("/api/meta", { headers: { authorization: `Bearer ${d.token}` } });
    setMeta(await m.json());
  }

  async function move(c: Case, to: Status) {
    const r = await api("POST", `/api/cases/${c.id}/transition`, { to, why: "via desk" });
    setMsg(r.status === 200 ? { kind: "info", text: `${c.id} is now ${to.replace("_", " ")}.` } : { kind: "error", text: `${r.status}: ${r.data.error}` });
    refresh();
  }

  async function create(e?: React.FormEvent) {
    e?.preventDefault();
    const r = await api("POST", "/api/cases", { ...form, amount: Number(form.amount) }, { "idempotency-key": key });
    if (r.status === 201) { setMsg({ kind: "info", text: `Opened ${r.data.id}.` }); setKey(crypto.randomUUID()); }
    else if (r.status === 200) setMsg({ kind: "info", text: `Same Idempotency-Key: ${r.data.id} returned, no second case created.` });
    else setMsg({ kind: "error", text: `${r.status}: ${r.data.error}` });
    refresh();
  }

  const walk: { label: string; as: string; run: () => Promise<void> | void }[] = [
    { label: "Sign in as the clerk and open a case", as: "ana.clerk", run: () => create() },
    { label: "Send the same request again (double click)", as: "ana.clerk", run: () => create() },
    { label: "Clerk tries to approve a case: refused", as: "ana.clerk", run: () => cases[0] && move(cases[0], "in_review") },
    { label: "Supervisor approves the 8,750 retro pay: over the limit", as: "sam.super", run: () => { const c = cases.find((x) => x.id === "C-1002"); return c && move(c, "approved"); } },
    { label: "Supervisor routes it to security review", as: "sam.super", run: () => { const c = cases.find((x) => x.id === "C-1002"); return c && move(c, "needs_security"); } },
    { label: "Security officer approves it", as: "rae.sec", run: () => { const c = cases.find((x) => x.id === "C-1002"); return c && move(c, "approved"); } },
  ];
  async function guided() {
    const s = walk[step];
    if (!s) return;
    if (me !== s.as) await signIn(s.as);
    await s.run();
    setStep(step + 1);
  }

  return (
    <main>
      <h1>Pay case desk</h1>
      <p className="lead">A small personnel-and-pay case system: a React front end over a Node.js REST API with token sign-in, role rules, idempotent intake and a request trace. Pick a person, then work the queue, or step through the guided path.</p>
      <Card title="Sign in" aside={me ? <Badge tone="ok">{me}</Badge> : <Badge tone="warn">signed out</Badge>}>
        <div className="row">{users.map((u) => <Button key={u.id} className={u.id === me ? "on" : ""} onClick={() => signIn(u.id)}>{u.name}</Button>)}</div>
      </Card>
      {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
      <Card title="Guided path" aside={<Button onClick={guided} disabled={step >= walk.length}>{step >= walk.length ? "Done" : `Step ${step + 1}: ${walk[step].label}`}</Button>}>
        <ol className="steps">{walk.map((w, i) => <li key={i} className={i < step ? "done" : i === step ? "now" : ""}>{w.label} <small>({w.as})</small></li>)}</ol>
      </Card>
      {token && (
        <>
          <Card title="Cases" aside={
            <select aria-label="Filter by status" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="">all</option>{(Object.keys(NEXT) as Status[]).map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
            </select>}>
            <table>
              <thead><tr><th>Case</th><th>Type</th><th>Employee</th><th className="num">Amount</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>{cases.map((c) => (
                <tr key={c.id}>
                  <td>{c.id}</td><td>{meta?.kinds[c.kind] ?? c.kind}<br /><small>{c.note}</small></td><td>{c.employee}</td>
                  <td className="num">{c.amount.toLocaleString()}</td><td><Badge tone={tone(c.status)}>{c.status.replace("_", " ")}</Badge></td>
                  <td>{NEXT[c.status].map((s) => <Button key={s} onClick={() => move(c, s)}>{s.replace("_", " ")}</Button>)}</td>
                </tr>))}</tbody>
            </table>
          </Card>
          <Card title="Open a case">
            <form onSubmit={create} className="row">
              <Field label="Type"><select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{Object.entries(meta?.kinds ?? {}).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
              <Field label="Employee"><input value={form.employee} onChange={(e) => setForm({ ...form, employee: e.target.value })} /></Field>
              <Field label="Amount"><input value={form.amount} inputMode="decimal" onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
              <Field label="Note"><input value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></Field>
              <Button type="submit">Open case</Button>
            </form>
          </Card>
          <Card title="Request trace" aside={<Button onClick={refresh}>Refresh</Button>}>
            <p className="lead">Every API call with who made it and why it was refused: what you would read first when a stakeholder says "it does not work".</p>
            <table>
              <thead><tr><th>Call</th><th>User</th><th>Status</th><th className="num">ms</th><th>Reason</th></tr></thead>
              <tbody>{trace.slice(0, 12).map((t, i) => <tr key={i}><td>{t.method} {t.path}</td><td>{t.user}</td><td><Badge tone={t.status < 300 ? "ok" : t.status < 500 ? "warn" : "bad"}>{t.status}</Badge></td><td className="num">{t.ms}</td><td>{t.note ?? ""}</td></tr>)}</tbody>
            </table>
          </Card>
        </>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
