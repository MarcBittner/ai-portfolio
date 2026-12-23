import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Run } from "../src/agent.js";
import type { Version } from "../src/db.js";
import type { Goal, Guardrails, PageSpec } from "../src/domain.js";
import type { Check } from "../src/gates.js";
import type { Arm, Canary } from "../src/sim.js";
import "./styles.css";

interface State { product: string; guardrails: Guardrails; live: Version; versions: Version[] }
type Published = Canary & { version: number; replaced: number };

let ws = "";
try { ws = sessionStorage.getItem("ws") ?? ""; } catch { /* storage blocked */ }
if (!ws) {
  ws = `w-${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`;
  try { sessionStorage.setItem("ws", ws); } catch { /* storage blocked */ }
}

async function api<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const res = await fetch(path, { method, headers: { "content-type": "application/json", "x-workspace-id": ws }, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await res.json().catch(() => ({ error: `The server answered ${res.status}` }));
  if (!res.ok) throw new Error(data.error ?? `The server answered ${res.status}`);
  return data as T;
}

const usd = (c: number) => `$${(c / 100).toFixed(2)}`;
const GOALS: [Goal, string][] = [["conversion", "Win more buyers"], ["order_value", "Earn more per order"], ["copy", "Refresh the copy"]];

function App() {
  const [state, setState] = useState<State>();
  const [draft, setDraft] = useState<PageSpec>();
  const [checks, setChecks] = useState<Check[]>([]);
  const [html, setHtml] = useState("");
  const [goal, setGoal] = useState<Goal>("conversion");
  const [run, setRun] = useState<Run>();
  const [result, setResult] = useState<Published>();
  const [by, setBy] = useState("Merchant");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const act = useCallback(async (label: string, fn: () => Promise<void>) => {
    setBusy(label); setError("");
    try { await fn(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  }, []);

  const load = (s: State) => { setState(s); setDraft(s.live.page); setBy("Merchant"); };
  useEffect(() => { void act("load", async () => load(await api<State>("/api/state"))); }, [act]);

  useEffect(() => {
    if (!draft) return;
    let stale = false;
    const t = setTimeout(() => {
      api<{ checks: Check[]; html: string | null }>("/api/preview", { draft }).then((p) => {
        if (stale) return;
        setChecks(p.checks);
        if (p.html) setHtml(p.html);
      }).catch((e) => setError((e as Error).message));
    }, 200);
    return () => { stale = true; clearTimeout(t); };
  }, [draft, state]);

  if (!state || !draft) return <main><h1>Funnel release desk</h1><p>{error || "Loading…"}</p></main>;

  const ask = (previous?: PageSpec) => act("agent", async () => {
    setResult(undefined);
    const r = await api<Run & { published: Published | null; state: State }>("/api/agent", { goal, previous });
    setRun(r);
    if (r.published) { load(r.state); setResult(r.published); } else { setDraft(r.draft); setBy("Agent"); setChecks(r.checks); }
  });
  const publish = () => act("publish", async () => {
    const r = await api<{ published: Published; state: State }>("/api/publish", { draft, by });
    load(r.state); setResult(r.published);
  });
  const rules = (patch: Partial<Guardrails>) => act("rules", async () => {
    setState(await api<State>("/api/guardrails", { ...state.guardrails, ...patch }, "PUT"));
  });
  const field = (key: "headline" | "subhead" | "cta" | "upsell_title" | "terms", label: string) => (
    <label>{label}<input value={draft[key]} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} /></label>
  );
  const price = (key: "price_cents" | "upsell_price_cents", label: string) => (
    <label>{label}<input type="number" step="1" min="5" value={draft[key] / 100} onChange={(e) => setDraft({ ...draft, [key]: Math.round(Number(e.target.value) * 100) })} /></label>
  );
  const green = checks.length > 0 && checks.every((c) => c.ok);
  const changed = JSON.stringify(draft) !== JSON.stringify(state.live.page);

  return (
    <main>
      <header>
        <div>
          <h1>Funnel release desk</h1>
          <p>Agents draft the landing page, checkout offer and upsell for <b>{state.product}</b>. Your margin rules decide what can go live.</p>
        </div>
        <button className="ghost" onClick={() => act("reset", async () => { load(await api<State>("/api/reset", {})); setRun(undefined); setResult(undefined); })}>Reset demo</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      <section className="rules">
        <h2>Your guardrails</h2>
        <Rule label="Margin floor %" value={state.guardrails.min_margin_pct} onSave={(v) => rules({ min_margin_pct: v })} />
        <Rule label="Max price change %" value={state.guardrails.max_price_change_pct} onSave={(v) => rules({ max_price_change_pct: v })} />
        <Rule label="Test traffic %" value={state.guardrails.canary_pct} onSave={(v) => rules({ canary_pct: v })} />
        <label className="tick"><input type="checkbox" checked={state.guardrails.agent_may_publish} onChange={(e) => rules({ agent_may_publish: e.target.checked })} />Agents may publish without asking me</label>
      </section>

      <div className="grid">
        <section>
          <h2>1. Ask the agent</h2>
          <div className="row">
            <select aria-label="Goal" value={goal} onChange={(e) => setGoal(e.target.value as Goal)}>
              {GOALS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
            <button disabled={!!busy} onClick={() => ask()}>{busy === "agent" ? "Agent working…" : "Draft a new version"}</button>
          </div>
          {run && <ol className="trace">{run.steps.map((s, i) => <li key={i}><code>{s.tool}</code> {s.summary}</li>)}</ol>}

          <h2>2. Edit the draft</h2>
          {field("headline", "Headline")}
          {field("subhead", "Subhead")}
          {draft.bullets.map((b, i) => (
            <label key={i}>Bullet {i + 1}<input value={b} onChange={(e) => setDraft({ ...draft, bullets: draft.bullets.map((x, j) => (j === i ? e.target.value : x)) })} /></label>
          ))}
          {field("cta", "Button text")}
          <div className="row">{price("price_cents", "Price $")}{price("upsell_price_cents", "Upsell price $")}</div>
          {field("upsell_title", "Upsell offer")}
          {field("terms", "Terms under the price")}
        </section>

        <section>
          <h2>Live preview of the draft</h2>
          <iframe title="Funnel preview" sandbox="" srcDoc={html} />
        </section>

        <section>
          <h2>3. Release checks</h2>
          <ul className="checks">{checks.map((c) => (
            <li key={c.id} className={c.ok ? "ok" : "bad"}><b>{c.ok ? "Pass" : "Fail"}</b><span>{c.name}<small>{c.detail}</small></span></li>
          ))}</ul>
          <div className="row">
            <button disabled={!green || !changed || !!busy} onClick={publish}>Publish to test traffic</button>
            {!green && run && <button className="ghost" disabled={!!busy} onClick={() => ask(draft)}>Send failures back to agent</button>}
          </div>
          {result && (
            <div className={`result ${result.promote ? "ok" : "bad"}`} role="status">
              <h3>{result.promote ? `Version ${result.version} is live` : `Version ${result.version} rolled back`}</h3>
              <p>{result.reason}</p>
              <div className="scroll"><table>
                <thead><tr><th></th><th>Version {result.replaced}</th><th>Version {result.version}</th></tr></thead>
                <tbody>
                  <Line label="Visitors" a={result.control} b={result.variant} f={(x) => x.visitors.toLocaleString("en-US")} />
                  <Line label="Conversion" a={result.control} b={result.variant} f={(x) => `${x.conversion_pct}%`} />
                  <Line label="Order value" a={result.control} b={result.variant} f={(x) => usd(x.order_value_cents)} />
                  <Line label="Margin per visitor" a={result.control} b={result.variant} f={(x) => "$" + (x.margin_per_visitor_cents / 100).toFixed(3)} />
                </tbody>
              </table></div>
              <small>Traffic is simulated by a fixed formula, not real shoppers.</small>
            </div>
          )}
        </section>
      </div>

      <div className="grid two">
        <section>
          <h2>Version history</h2>
          <div className="scroll"><table>
            <thead><tr><th>Version</th><th>By</th><th>Price</th><th>Headline</th><th>Outcome</th><th></th></tr></thead>
            <tbody>{state.versions.map((v) => (
              <tr key={v.n}>
                <td>{v.n}</td><td>{v.by}</td><td>{usd(v.page.price_cents)}</td><td>{v.page.headline}</td><td>{v.note}</td>
                <td>{v.live ? <b>Live</b> : <button className="ghost" onClick={() => act("rollback", async () => { load(await api<State>("/api/rollback", { version: v.n })); setResult(undefined); })}>Make live</button>}</td>
              </tr>
            ))}</tbody>
          </table></div>
        </section>
        <Orders />
      </div>
    </main>
  );
}

function Rule({ label, value, onSave }: { label: string; value: number; onSave: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const save = () => { if (text !== String(value)) onSave(Number(text)); };
  return <label>{label}<input type="number" value={text} onChange={(e) => setText(e.target.value)} onBlur={save} onKeyDown={(e) => e.key === "Enter" && save()} /></label>;
}

function Line({ label, a, b, f }: { label: string; a: Arm; b: Arm; f: (x: Arm) => string }) {
  return <tr><th>{label}</th><td>{f(a)}</td><td>{f(b)}</td></tr>;
}

function Orders() {
  const [platform, setPlatform] = useState("shopify");
  const [out, setOut] = useState("");
  const [key, setKey] = useState(() => `test-${Date.now()}`);
  const place = async (k: string) => {
    try { setOut(JSON.stringify(await api("/api/orders", { platform, add_upsell: true, idempotency_key: k }), null, 2)); } catch (e) { setOut((e as Error).message); }
  };
  return (
    <section>
      <h2>Order service</h2>
      <p>The same funnel sells beside any store, or with none.</p>
      <div className="row">
        <select aria-label="Store platform" value={platform} onChange={(e) => { setPlatform(e.target.value); setKey(`test-${Date.now()}`); setOut(""); }}>
          <option value="shopify">Shopify</option><option value="woocommerce">WooCommerce</option><option value="bigcommerce">BigCommerce</option><option value="custom">Custom stack</option><option value="none">No store platform</option>
        </select>
        <button onClick={() => place(key)}>Place test order</button>
      </div>
      <small>Press twice: the second call replays the first order instead of charging again.</small>
      {out && <pre>{out}</pre>}
    </section>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
