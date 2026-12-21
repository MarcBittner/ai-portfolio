import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Badge, Button, Card, Field, Notice } from "./ui";

type Status = "needs_scoping" | "ready" | "assigned" | "in_progress" | "done" | "cancelled";
interface Job { id: string; category: string; member: string; address: string; note: string; estimateHours?: number; owner?: string; status: Status; history: { by: string; to: Status; why: string }[] }
interface Trace { at: number; method: string; path: string; status: number; ms: number; user: string; note?: string }
interface Meta { categories: Record<string, string>; visitLimitHours: number; maxActive: number; handymen: { id: string; name: string; active: number }[] }
interface User { id: string; name: string }

const tone = (s: Status) => (s === "done" ? "ok" : s === "cancelled" ? "bad" : s === "needs_scoping" ? "warn" : "info");
const label = (s: string) => s.replace("_", " ");

function App() {
  const [users, setUsers] = useState<User[]>([]);
  const [token, setToken] = useState("");
  const [me, setMe] = useState("");
  const [meta, setMeta] = useState<Meta>();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [trace, setTrace] = useState<Trace[]>([]);
  const [filter, setFilter] = useState("");
  const [msg, setMsg] = useState<{ kind: "error" | "info"; text: string }>();
  const [form, setForm] = useState({ category: "other", member: "M2400", address: "20 Cedar Rd", note: "" });
  const [key, setKey] = useState(() => crypto.randomUUID());
  const [pick, setPick] = useState<Record<string, string>>({});
  const [step, setStep] = useState(0);

  const api = useCallback(async (method: string, path: string, body?: unknown, extra: Record<string, string> = {}, tok = token) => {
    const r = await fetch(path, { method, headers: { "content-type": "application/json", ...(tok ? { authorization: `Bearer ${tok}` } : {}), ...extra }, body: body === undefined ? undefined : JSON.stringify(body) });
    return { status: r.status, data: await r.json() };
  }, [token]);

  const refresh = useCallback(async () => {
    if (!token) return;
    const [j, t, m] = await Promise.all([api("GET", `/api/jobs${filter ? `?status=${filter}` : ""}`), api("GET", "/api/trace"), api("GET", "/api/meta")]);
    if (j.status === 200) setJobs(j.data);
    if (t.status === 200) setTrace(t.data);
    if (m.status === 200) setMeta(m.data);
  }, [api, filter, token]);

  useEffect(() => { fetch("/api/users").then((r) => r.json()).then(setUsers).catch(() => setMsg({ kind: "error", text: "Could not load the sign-in list." })); }, []);
  useEffect(() => { refresh(); }, [refresh]);

  async function signIn(id: string) {
    const r = await fetch("/api/token", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ user: id }) });
    const d = await r.json();
    setToken(d.token); setMe(id); setMsg({ kind: "info", text: `Signed in as ${d.user.name}.` });
    return d.token as string;
  }

  async function move(id: string, to: Status, extra: Record<string, unknown> = {}, tok?: string) {
    const r = await api("POST", `/api/jobs/${id}/transition`, { to, ...extra }, {}, tok);
    setMsg(r.status === 200 ? { kind: "info", text: `${id} is now ${label(to)}.` } : { kind: "error", text: `${r.status}: ${r.data.error}` });
    await refresh();
  }

  async function create(tok?: string) {
    const r = await api("POST", "/api/jobs", form, { "idempotency-key": key }, tok);
    if (r.status === 201) { setMsg({ kind: "info", text: `Opened ${r.data.id}: ${label(r.data.status)}.` }); setKey(crypto.randomUUID()); }
    else if (r.status === 200) setMsg({ kind: "info", text: `Same Idempotency-Key: ${r.data.id} returned, no second job created.` });
    else setMsg({ kind: "error", text: `${r.status}: ${r.data.error}` });
    await refresh();
  }

  const walk: { label: string; run: () => Promise<void> }[] = [
    { label: "Mia (member) asks for help with a vague problem: it is held for scoping, not guessed at", run: async () => { await fetch("/api/reset", { method: "POST" }); setPick({}); const t = await signIn("mia.member"); await create(t); } },
    { label: "Dan (dispatcher) tries to assign the 6-hour deck job: refused, beyond a standard visit", run: async () => { const t = await signIn("dan.dispatch"); await move("J-1003", "assigned", { handyman: "hal.handy" }, t); } },
    { label: "Dan assigns the faucet job to Hank, who already has two active jobs: allowed, and Hank is now at the limit", run: async () => { await move("J-1001", "assigned", { handyman: "hank.handy" }); } },
    { label: "Dan tries to give Hank one more ready job: refused, three active jobs is the cap", run: async () => { await move("J-1006", "assigned", { handyman: "hank.handy" }); } },
    { label: "Hal (handyman) tries to close Hank's painting job: refused, only the owner can", run: async () => { const t = await signIn("hal.handy"); await move("J-1005", "done", { why: "looks fine" }, t); } },
    { label: "Hank closes his painting job with a completion note", run: async () => { const t = await signIn("hank.handy"); await move("J-1005", "done", { why: "Two coats applied, cleaned up, member signed off." }, t); } },
  ];

  async function reset() {
    await fetch("/api/reset", { method: "POST" });
    setStep(0); setPick({}); setMsg({ kind: "info", text: "Demo data reset." });
    await refresh();
  }

  async function runStep() {
    const s = walk[step];
    if (!s) return;
    await s.run();
    setStep(step + 1);
  }

  const actions = (j: Job): { to: Status; extra?: Record<string, unknown>; text: string }[] => {
    const h = pick[j.id] ?? meta?.handymen[0]?.id;
    switch (j.status) {
      case "needs_scoping": return [{ to: "ready", extra: { estimateHours: 2 }, text: "scope: 2 h" }, { to: "cancelled", text: "cancel" }];
      case "ready": return [{ to: "assigned", extra: { handyman: h }, text: "assign" }, { to: "cancelled", text: "cancel" }];
      case "assigned": return [{ to: "in_progress", text: "start" }, { to: "assigned", extra: { handyman: h, why: "rebalancing" }, text: "reassign" }, { to: "cancelled", text: "cancel" }];
      case "in_progress": return [{ to: "done", extra: { why: "Finished and checked with the member." }, text: "close" }];
      default: return [];
    }
  };

  return (
    <main>
      <h1>Membership dispatch desk</h1>
      <p className="lead">Home-repair jobs for members, each with exactly one owner. Vague requests wait for scoping, long jobs need an ops lead, a handyman is capped at {meta?.maxActive ?? 3} active jobs, and only the owner can start or close a job.</p>
      {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
      <Card title="Guided path" aside={<span><Button onClick={reset}>Reset demo data</Button><Button onClick={runStep} disabled={step >= walk.length}>{step >= walk.length ? "Done" : `Run step ${step + 1}`}</Button></span>}>
        <ol className="steps">{walk.map((s, i) => <li key={i} className={i < step ? "done" : i === step ? "now" : ""}>{s.label}</li>)}</ol>
      </Card>
      <Card title="Sign in as">
        <div className="row">{users.map((u) => <Button key={u.id} className={me === u.id ? "on" : ""} onClick={() => signIn(u.id)}>{u.name}</Button>)}</div>
      </Card>
      {token && (
        <>
          <Card title="Jobs" aside={<select aria-label="status filter" value={filter} onChange={(e) => setFilter(e.target.value)}><option value="">all</option>{["needs_scoping", "ready", "assigned", "in_progress", "done", "cancelled"].map((s) => <option key={s} value={s}>{label(s)}</option>)}</select>}>
            <table>
              <thead><tr><th>Job</th><th>Work</th><th className="num">Est. h</th><th>Owner</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>{jobs.map((j) => (
                <tr key={j.id}>
                  <td>{j.id}<br /><small>{j.member}</small></td>
                  <td>{meta?.categories[j.category] ?? j.category}<br /><small>{j.address}: {j.note}</small></td>
                  <td className="num">{j.estimateHours ?? "?"}</td>
                  <td>{j.owner ?? ""}</td>
                  <td><Badge tone={tone(j.status)}>{label(j.status)}</Badge></td>
                  <td>
                    {(j.status === "ready" || j.status === "assigned") && <select aria-label={`handyman for ${j.id}`} value={pick[j.id] ?? meta?.handymen[0]?.id} onChange={(e) => setPick({ ...pick, [j.id]: e.target.value })}>{meta?.handymen.map((h) => <option key={h.id} value={h.id}>{h.name} ({h.active} active)</option>)}</select>}
                    {actions(j).map((a) => <Button key={a.text} onClick={() => move(j.id, a.to, a.extra)}>{a.text}</Button>)}
                  </td>
                </tr>))}</tbody>
            </table>
          </Card>
          <Card title="Request a repair">
            <form onSubmit={(e) => { e.preventDefault(); create(); }} className="row">
              <Field label="Type"><select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>{Object.entries(meta?.categories ?? {}).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
              <Field label="Member"><input value={form.member} onChange={(e) => setForm({ ...form, member: e.target.value })} /></Field>
              <Field label="Address"><input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></Field>
              <Field label="What is wrong"><input value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></Field>
              <Button type="submit">Open job</Button>
            </form>
          </Card>
          <Card title="Request trace" aside={<Button onClick={refresh}>Refresh</Button>}>
            <p className="lead">Every API call with who made it and why it was refused: what you read first when a member or handyman says "it does not work".</p>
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
