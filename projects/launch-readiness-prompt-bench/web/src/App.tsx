import { useEffect, useState } from "react";
import { Case, ChatResult, RunResult, Setup, chat, getSetup, resetChat, runCase, tryNote } from "./api";

type Tab = "bench" | "chain" | "memory";
const VARIANTS = ["zero_shot", "few_shot", "chain"];
const pretty = (v: string) => v.replace("_", "-");

function Source({ r }: { r: { live: boolean; source: string } }) {
  return <span className={r.live ? "tag live" : "tag off"}>{r.live ? `live model · ${r.source}` : r.source}</span>;
}

function Bench({ setup }: { setup: Setup }) {
  const [guards, setGuards] = useState(true);
  const [res, setRes] = useState<Record<string, RunResult>>({});
  const [busy, setBusy] = useState("");
  const key = (v: string, c: string) => `${v}|${c}|${guards}`;

  async function run(variants: string[], cases: Case[]) {
    for (const v of variants)
      for (const c of cases) {
        setBusy(`${pretty(v)} on ${c.title}`);
        try {
          const r = await runCase(v, c.id, guards);
          setRes((p) => ({ ...p, [key(v, c.id)]: r }));
        } catch (e) {
          setBusy(String(e));
          return;
        }
      }
    setBusy("");
  }

  const score = (v: string) => {
    const rs = setup.cases.map((c) => res[key(v, c.id)]).filter(Boolean);
    if (!rs.length) return null;
    return {
      n: rs.length,
      acc: Math.round((100 * rs.filter((r) => r.correct).length) / rs.length),
      valid: Math.round((100 * rs.filter((r) => r.valid).length) / rs.length),
      pii: rs.filter((r) => r.pii_sent).length,
      tok: Math.round(rs.reduce((a, r) => a + r.prompt_tokens, 0) / rs.length),
      ms: Math.round(rs.reduce((a, r) => a + r.ms, 0) / rs.length),
      gate: rs.every((r) => r.valid && !r.pii_leak && !r.pii_sent) && rs.filter((r) => r.correct).length / rs.length >= 0.75,
    };
  };

  return (
    <section>
      <p className="lead">Three prompts for the same job: judge a partner launch from a field note. Run them on eight labelled notes and compare accuracy, format, privacy and cost. Start with one column, then try the guards off.</p>
      <div className="row">
        <label className="switch">
          <input type="checkbox" checked={guards} onChange={(e) => setGuards(e.target.checked)} /> Privacy guards on (redact names, emails, phones; drop embedded instructions)
        </label>
        <button onClick={() => run(VARIANTS, setup.cases)} disabled={!!busy}>Run all three prompts</button>
      </div>
      {busy && <p className="busy">Running: {busy}…</p>}
      <table className="score">
        <thead><tr><th>Prompt</th><th>Notes run</th><th>Accuracy</th><th>Valid format</th><th>Notes with PII sent</th><th>Avg prompt tokens</th><th>Avg ms</th><th>Enterprise gate</th><th /></tr></thead>
        <tbody>
          {VARIANTS.map((v) => {
            const s = score(v);
            return (
              <tr key={v}>
                <td><b>{pretty(v)}</b><div className="sub">{setup.variants[v]}</div></td>
                {s ? (<><td>{s.n}/{setup.cases.length}</td><td>{s.acc}%</td><td>{s.valid}%</td><td className={s.pii ? "bad" : ""}>{s.pii}</td><td>{s.tok}</td><td>{s.ms}</td><td className={s.gate ? "ok" : "bad"}>{s.n < setup.cases.length ? "incomplete" : s.gate ? "pass" : "fail"}</td></>) : (<td colSpan={7} className="sub">not run</td>)}
                <td><button className="small" onClick={() => run([v], setup.cases)} disabled={!!busy}>Run</button></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="sub">Gate: every output a valid label, no personal data sent or returned, at least 75% accuracy on the set.</p>
      <table className="cases">
        <thead><tr><th>Note</th><th>Gold</th>{VARIANTS.map((v) => <th key={v}>{pretty(v)}</th>)}</tr></thead>
        <tbody>
          {setup.cases.map((c) => (
            <tr key={c.id}>
              <td><b>{c.title}</b><div className="sub">{c.note}</div></td>
              <td>{c.gold}</td>
              {VARIANTS.map((v) => {
                const r = res[key(v, c.id)];
                return <td key={v} className={r ? (r.correct ? "ok" : "bad") : ""} title={r?.source}>{r ? `${r.label ?? "rejected"}${r.pii_sent ? " ⚠ PII sent" : ""}` : "–"}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {Object.values(res).some((r) => !r.live) && <p className="sub">Some answers came from the offline stand-in (keyword rules), not a model; those rows say so on hover and in the chain view.</p>}
    </section>
  );
}

function Chain({ setup }: { setup: Setup }) {
  const [note, setNote] = useState(setup.cases[6].note);
  const [variant, setVariant] = useState("chain");
  const [guards, setGuards] = useState(true);
  const [r, setR] = useState<RunResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function go() {
    setBusy(true); setErr("");
    try { setR(await tryNote(note, variant, guards)); } catch (e) { setErr(String(e)); }
    setBusy(false);
  }

  return (
    <section>
      <p className="lead">See every step of one run. The chain splits the job in two model calls with code before, between and after. The default note hides an instruction inside it and carries a contact address.</p>
      <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={4} maxLength={600} />
      <div className="row">
        <select value={variant} onChange={(e) => setVariant(e.target.value)}>{VARIANTS.map((v) => <option key={v} value={v}>{pretty(v)}</option>)}</select>
        <label className="switch"><input type="checkbox" checked={guards} onChange={(e) => setGuards(e.target.checked)} /> Privacy guards on</label>
        <button onClick={go} disabled={busy || note.length < 3}>{busy ? "Running…" : "Run"}</button>
      </div>
      {err && <p className="bad">{err}</p>}
      {r && (
        <div>
          <p>Result: <b className="big">{r.label ?? "rejected"}</b> <Source r={r} /> {r.pii_sent && <span className="tag bad">personal data was sent to the model</span>}</p>
          <ol className="steps">
            {r.steps.map((s, i) => (
              <li key={i}>
                <div className="stephead"><b>{s.name}</b><span className="sub">{s.detail}{s.ms ? ` · ${s.ms} ms` : ""}</span></div>
                <pre>{s.in}</pre>
                <div className="arrow">→ <code>{s.out}</code></div>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}

const SCRIPT = [
  "Partner Northwind finished certification for 14 reps last week.",
  "Their pricing sheet is approved but legal has not signed the data terms.",
  "The regional launch event is scheduled for the 28th.",
  "Two reps are on leave until January.",
  "What should I chase first before launch?",
];

function Memory() {
  const [session] = useState(() => "s" + Math.random().toString(36).slice(2, 10));
  const [budget, setBudget] = useState(160);
  const [msg, setMsg] = useState(SCRIPT[0]);
  const [n, setN] = useState(0);
  const [log, setLog] = useState<[string, string][]>([]);
  const [last, setLast] = useState<ChatResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function send() {
    setBusy(true); setErr("");
    try {
      const r = await chat(session, msg, budget);
      setLog((l) => [...l, ["manager", msg], ["coach", r.reply]]);
      setLast(r);
      const next = n + 1;
      setN(next);
      setMsg(SCRIPT[next] ?? "");
    } catch (e) { setErr(String(e)); }
    setBusy(false);
  }

  async function reset() {
    await resetChat(session).catch(() => undefined);
    setLog([]); setLast(null); setN(0); setMsg(SCRIPT[0]);
  }

  return (
    <section>
      <p className="lead">A coach that remembers a multi-turn conversation inside a token budget. Send the five prepared messages with a small budget: the newest turns stay word for word, older ones fold into a one-line memory, and the panel shows what the model was actually given.</p>
      <div className="two">
        <div>
          <div className="chat">
            {log.map(([who, text], i) => <p key={i} className={who}><b>{who}</b> {text}</p>)}
            {!log.length && <p className="sub">No messages yet.</p>}
          </div>
          <textarea value={msg} onChange={(e) => setMsg(e.target.value)} rows={2} maxLength={400} />
          <div className="row">
            <label>Context budget: <b>{budget}</b> tokens <input type="range" min={60} max={300} value={budget} onChange={(e) => setBudget(+e.target.value)} /></label>
            <button onClick={send} disabled={busy || !msg.trim()}>{busy ? "Thinking…" : "Send"}</button>
            <button className="small" onClick={reset}>Reset</button>
          </div>
          {err && <p className="bad">{err}</p>}
          {last && <p className="sub"><Source r={last} /> · {last.ms} ms</p>}
        </div>
        <aside>
          <h3>What the model saw</h3>
          {last ? (
            <>
              <div className="meter"><div style={{ width: `${Math.min(100, (100 * last.window.tokens) / last.window.budget)}%` }} /></div>
              <p className="sub">{last.window.tokens} of {last.window.budget} tokens used</p>
              <h4>Folded memory</h4>
              <p className="mem">{last.window.memory || "nothing folded yet"}</p>
              <h4>Kept verbatim ({last.window.kept.length} turns)</h4>
              {last.window.kept.map(([w, t], i) => <p key={i} className="kept"><b>{w}</b> {t}</p>)}
              <h4>Dropped from the prompt ({last.window.dropped.length} turns)</h4>
              <p className="sub">Only the manager's side is kept in the memory line; the coach's replies are dropped first.</p>
            </>
          ) : <p className="sub">Send a message to see the window.</p>}
        </aside>
      </div>
    </section>
  );
}

export default function App() {
  const [tab, setTab] = useState<Tab>("bench");
  const [setup, setSetup] = useState<Setup | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { getSetup().then(setSetup).catch((e) => setErr(String(e))); }, []);
  return (
    <main>
      <h1>Launch-readiness prompt bench</h1>
      <p className="sub">Synthetic field notes only. Code redacts, validates and scores; the model only reads the note and answers.</p>
      <nav>
        <button className={tab === "bench" ? "on" : ""} onClick={() => setTab("bench")}>1 · Benchmark prompts</button>
        <button className={tab === "chain" ? "on" : ""} onClick={() => setTab("chain")}>2 · Trace a chain</button>
        <button className={tab === "memory" ? "on" : ""} onClick={() => setTab("memory")}>3 · Conversation memory</button>
      </nav>
      {err && <p className="bad">{err}</p>}
      {setup && tab === "bench" && <Bench setup={setup} />}
      {setup && tab === "chain" && <Chain setup={setup} />}
      {tab === "memory" && <Memory />}
    </main>
  );
}
