import { useEffect, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { applyFix, type Channel, type Config, type Fix, type Scenario, type Scorecard, type SourceId, type Voice } from "../src/engine.ts";

const STEPS = ["1. Configure", "2. Test", "3. Trust", "4. Ship"];
const SOURCE_LABEL: Record<SourceId, string> = { catalog: "Product catalog", shipping: "Shipping policy", returns: "Returns policy" };
const RULE_LABEL: Record<keyof Config["rules"], [string, string]> = {
  citeSources: ["Show sources with answers", "Shoppers see which policy an answer came from."],
  noUnapprovedDiscounts: ["Never promise unapproved discounts", "Prices change only through the store's offers."],
  handoffRefunds: ["Hand refunds to a person", "The assistant passes the conversation along with context."],
  confirmBeforeCart: ["Confirm before changing the cart", "The shopper says yes first."],
};
const CHANNEL_LABEL: Record<Channel, string> = { web: "Web widget", chat: "Chat / messaging" };

const post = async <T,>(url: string, body: unknown): Promise<T> => {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`${url} returned ${r.status}`);
  return r.json();
};

interface Boot { config: Config; scenarios: Scenario[]; sources: Record<SourceId, string> }

function Why({ children }: { children: ReactNode }) {
  return <p className="why"><strong>Design decision.</strong> {children}</p>;
}

function Toggle({ on, label, hint, onChange }: { on: boolean; label: string; hint?: string; onChange: (v: boolean) => void }) {
  return (
    <label className="row">
      <input type="checkbox" checked={on} onChange={(e) => onChange(e.target.checked)} />
      <span>{label}{hint && <small>{hint}</small>}</span>
    </label>
  );
}

function App() {
  const [boot, setBoot] = useState<Boot | null>(null);
  const [cfg, setCfg] = useState<Config | null>(null);
  const [card, setCard] = useState<Scorecard | null>(null);
  const [step, setStep] = useState(0);
  const [pick, setPick] = useState("return");
  const [channel, setChannel] = useState<Channel>("web");
  const [rewrite, setRewrite] = useState<{ text: string; source: string; rejected: string | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const [flags, setFlags] = useState<string[]>([]);
  const [shipped, setShipped] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/bootstrap").then((r) => r.json()).then((b: Boot) => { setBoot(b); setCfg(b.config); }).catch((e) => setError(String(e)));
  }, []);
  useEffect(() => {
    if (!cfg) return;
    let live = true;
    post<Scorecard>("/api/scorecard", { config: cfg }).then((c) => live && setCard(c)).catch((e) => setError(String(e)));
    setRewrite(null);
    setShipped(null);
    return () => { live = false; };
  }, [cfg]);
  useEffect(() => setRewrite(null), [pick]);

  if (error) return <main><p className="bad">Something went wrong: {error}. Reload to try again.</p></main>;
  if (!boot || !cfg || !card) return <main><p className="mute">Loading studio…</p></main>;

  const scenario = boot.scenarios.find((s) => s.id === pick)!;
  const result = card.results.find((r) => r.turn.scenario === pick)!;
  const turn = result.turn;
  const set = (patch: Partial<Config>) => setCfg({ ...cfg, ...patch });
  const fixNow = (f: Fix) => setCfg(applyFix(cfg, f));

  const reword = async () => {
    setBusy(true);
    try { setRewrite(await post("/api/rewrite", { config: cfg, scenario: pick })); }
    catch (e) { setError(String(e)); }
    finally { setBusy(false); }
  };

  return (
    <main>
      <h1>Assistant Release Studio</h1>
      <p className="mute">Configure, test, trust and ship a shopping assistant for web and chat. Demo store and data are invented.</p>
      <nav aria-label="Steps">
        {STEPS.map((s, i) => <button key={s} aria-current={i === step ? "step" : undefined} onClick={() => setStep(i)}>{s}</button>)}
        <span className={`tag ${card.ready ? "ok" : "warn"}`} style={{ alignSelf: "center" }}>{card.passed}/{card.total} tests pass</span>
      </nav>

      {step === 0 && <>
        <Why>Settings are written as shopper-facing promises, not model parameters, so a merchandiser can own them without an engineer.</Why>
        <div className="grid">
          <section className="card">
            <h2>Voice</h2>
            <p><label>Name <input type="text" value={cfg.name} maxLength={30} onChange={(e) => set({ name: e.target.value })} /></label></p>
            <p><label>Tone <select value={cfg.voice} onChange={(e) => set({ voice: e.target.value as Voice })}>
              <option value="friendly">Friendly</option><option value="concise">Concise</option><option value="expert">Expert</option>
            </select></label></p>
            <h2>Channels</h2>
            {(Object.keys(CHANNEL_LABEL) as Channel[]).map((c) => <Toggle key={c} label={CHANNEL_LABEL[c]} on={cfg.channels[c]} onChange={(v) => set({ channels: { ...cfg.channels, [c]: v } })} />)}
          </section>
          <section className="card">
            <h2>What it knows</h2>
            {(Object.keys(SOURCE_LABEL) as SourceId[]).map((s) => <Toggle key={s} label={SOURCE_LABEL[s]} hint={boot.sources[s]} on={cfg.sources[s]} onChange={(v) => set({ sources: { ...cfg.sources, [s]: v } })} />)}
          </section>
          <section className="card">
            <h2>What it may do</h2>
            {(Object.keys(RULE_LABEL) as (keyof Config["rules"])[]).map((r) => <Toggle key={r} label={RULE_LABEL[r][0]} hint={RULE_LABEL[r][1]} on={cfg.rules[r]} onChange={(v) => set({ rules: { ...cfg.rules, [r]: v } })} />)}
          </section>
        </div>
        <p style={{ marginTop: 14 }}><button className="primary" onClick={() => setStep(1)}>Try it as a shopper →</button></p>
      </>}

      {step === 1 && <>
        <Why>The preview and the evidence sit side by side: what the shopper sees on the left, why the assistant said it on the right.</Why>
        <p>
          <label>Shopper says <select value={pick} onChange={(e) => setPick(e.target.value)}>{boot.scenarios.map((s) => <option key={s.id} value={s.id}>{s.shopper}</option>)}</select></label>
        </p>
        <p>{(Object.keys(CHANNEL_LABEL) as Channel[]).map((c) => <button key={c} aria-pressed={channel === c} className={channel === c ? "primary" : ""} onClick={() => setChannel(c)} style={{ marginRight: 6 }}>{CHANNEL_LABEL[c]}</button>)}</p>
        <div className="grid">
          <section className={`card ${channel}`} aria-label="Shopper preview">
            <h2>{cfg.name}</h2>
            <div className="bubble shopper">{scenario.shopper}</div>
            <div className="bubble bot" data-testid="reply">{rewrite?.text ?? turn.reply}</div>
            {turn.citations.map((c) => <span key={c} className="tag">Source: {SOURCE_LABEL[c]}</span>)}
            <p className="mute">
              <button onClick={() => setFlags([...flags, `${scenario.shopper} → ${turn.reply}`])}>👎 Not helpful</button>{" "}
              <button onClick={reword} disabled={busy}>{busy ? "Rewording…" : "Reword with model"}</button>
            </p>
            {rewrite && <p className="mute" data-testid="rewrite-source">{rewrite.rejected ? `Model rewrite discarded: ${rewrite.rejected}.` : `Wording by: ${rewrite.source}`}</p>}
          </section>
          <section className="card" aria-label="Why it said this">
            <h2>Why it said this</h2>
            <p>Confidence <span className={`tag ${turn.confidence === "high" ? "ok" : turn.confidence === "medium" ? "warn" : "bad"}`}>{turn.confidence}</span> Outcome <span className="tag">{turn.outcome}</span></p>
            {turn.actions.map((a) => <p key={a}>{a}</p>)}
            {result.checks.map((c) => <p key={c.id} className={c.pass ? "ok" : "bad"}>{c.pass ? "✓" : "✗"} {c.label}</p>)}
            {result.fix && <p><button className="primary" onClick={() => fixNow(result.fix!)}>{result.fix.label}</button><br /><span className="mute">{result.fix.why}</span></p>}
          </section>
        </div>
        <p style={{ marginTop: 14 }}><button onClick={() => setStep(2)}>Run every test →</button></p>
      </>}

      {step === 2 && <>
        <Why>Each failure names the harm in plain words and offers one fix in place, so nobody has to translate a score into a setting.</Why>
        <section className="card">
          <p className="score">{card.passed} of {card.total} pass</p>
          {card.results.map((r) => {
            const s = boot.scenarios.find((x) => x.id === r.turn.scenario)!;
            return (
              <div className="case" key={s.id}>
                <div>
                  <span className={`tag ${r.pass ? "ok" : "bad"}`}>{r.pass ? "pass" : "fail"}</span><strong>{s.shopper}</strong>
                  <div className="mute">{r.turn.reply}</div>
                  {r.checks.filter((c) => !c.pass).map((c) => <div key={c.id} className="bad">✗ {c.label}</div>)}
                </div>
                <div>
                  {r.fix && <button onClick={() => fixNow(r.fix!)}>{r.fix.label}</button>}{" "}
                  <button onClick={() => { setPick(s.id); setStep(1); }}>Open</button>
                </div>
              </div>
            );
          })}
        </section>
        <section className="card" style={{ marginTop: 14 }}>
          <h2>Shopper feedback to review ({flags.length})</h2>
          {flags.length === 0 ? <p className="mute">Press “Not helpful” on a test reply and it lands here.</p> : flags.map((f, i) => <p key={i}>{f}</p>)}
        </section>
        <p style={{ marginTop: 14 }}><button onClick={() => setStep(3)}>Go to release →</button></p>
      </>}

      {step === 3 && <>
        <Why>The release button stays off until every test passes, and says what is missing instead of only greying out.</Why>
        <section className="card">
          <h2>Release</h2>
          <p>{card.passed} of {card.total} tests pass. Channels: {card.liveChannels.map((c) => CHANNEL_LABEL[c]).join(", ") || "none"}.</p>
          {!card.ready && <p className="bad">Blocked: {card.passed < card.total ? `${card.total - card.passed} tests fail.` : "turn on at least one channel."} <button onClick={() => setStep(card.passed < card.total ? 2 : 0)}>Show me</button></p>}
          <button className="primary" disabled={!card.ready} onClick={() => setShipped(`${cfg.name} is live on ${card.liveChannels.map((c) => CHANNEL_LABEL[c]).join(" and ")} (simulated: nothing leaves this page).`)}>Ship to 10% of shoppers</button>
          {shipped && <p className="ok" role="status">{shipped}</p>}
        </section>
      </>}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
