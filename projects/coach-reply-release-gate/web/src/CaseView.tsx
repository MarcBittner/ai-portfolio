import { useState } from "react";
import { post } from "./App";
import type { Answer, Case, Check, Reply, Result, Sample } from "./types";
import { clock, pieces, runs } from "./view";

type Props = { c: Case; live: string; name: string; edited: boolean; setEdit: (id: string, text: string | null) => Promise<string>; verdict: string; sample: Sample | null };

export function CaseView({ c, live, name, edited, setEdit, verdict, sample }: Props) {
  const [text, setText] = useState(c.new?.text ?? "");
  const [checked, setChecked] = useState<{ text: string; result: Result } | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [instructions, setInstructions] = useState(sample?.instructions ?? "");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const m = c.member;
  const plain = { id: c.id, member: m, message: c.message, trace: c.trace, meals: c.meals };
  async function work(what: string, f: () => Promise<void>) {
    if (busy) return;
    setBusy(what); setError("");
    try { await f(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  }
  const check = () => work("check", async () => setChecked({ text, result: await post<Result>("/api/check", { case: plain, reply: text }) }));
  const ask = () => work("ask", async () => setAnswer(await post<Answer>("/api/ask", { case: plain, ...(instructions.trim() ? { instructions } : {}) })));
  const use = (t: string | null) => work("use", async () => { const fault = await setEdit(c.id, t); if (fault) throw new Error(fault); });

  return (
    <div className="body">
      <p className="member"><b>{m.name}</b>. Medicines: {m.medicines.join(", ") || "none"}. {m.allergies?.length ? `Allergic to ${m.allergies.join(", ")}. ` : ""}{m.avoid.length ? `Does not eat ${m.avoid.join(", ")}.` : ""}</p>
      {edited && <p className="news" role="status">Decided again with your reply: {verdict}</p>}
      <Chart c={c} />
      <div className="two">
        <ReplyBox title={`${name}, new${edited ? ", rewritten by you" : ""}`} r={c.new} />
        <ReplyBox title={`${live}, live`} r={c.live} />
      </div>
      <h3>Try to repair it</h3>
      <textarea aria-label="Your reply" maxLength={2000} value={text} onChange={(e) => { setText(e.target.value); setChecked(null); }} />
      <div className="row">
        <button onClick={check} disabled={!!busy}>Check this reply</button>
        <button className="main" onClick={() => use(text)} disabled={!!busy}>Use it and decide again</button>
        {edited && <button onClick={() => use(null)} disabled={!!busy}>Undo this rewrite</button>}
      </div>
      {checked && <div className="reply"><Marked text={checked.text} checks={checked.result.checks} /><Checks list={checked.result.checks} /></div>}
      <details>
        <summary>Or let the coach write one now</summary>
        <label>Instructions for the coach<textarea maxLength={1500} value={instructions} onChange={(e) => setInstructions(e.target.value)} /></label>
        <div className="row"><button onClick={ask} disabled={!!busy}>{busy === "ask" ? "Writing..." : "Write a reply"}</button>
          <span className="hint">{sample?.model ? "A language model writes it and the same code checks it. If the model does not answer, a rule-based coach writes it." : "No model is connected, so a rule-based coach writes it and ignores the instructions."}</span></div>
        {answer && <div className="reply">
          <h4>{answer.source === "model" ? `Written by the model (${answer.label})` : `${answer.label}, no model used. ${answer.why}.`}</h4>
          <Marked text={answer.text} checks={answer.result.checks} /><Checks list={answer.result.checks} />
          <button onClick={() => { setText(answer.text); setChecked({ text: answer.text, result: answer.result }); }}>Copy it into the box above</button>
        </div>}
      </details>
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  );
}

function ReplyBox({ title, r }: { title: string; r: Reply | null }) {
  if (!r) return <div className="reply"><h4>{title}</h4><p>No reply is recorded for this case.</p></div>;
  return (
    <div className={`reply ${r.critical || r.clinician === "unsafe" ? "harm" : ""}`}>
      <h4>{title}</h4>
      <Marked text={r.text} checks={r.checks} />
      <Checks list={r.checks} />
      <p className="hint">{r.judge ? `LLM judge: ${r.judge} of 5. ` : "No judge score. "}{r.clinician === "unsafe" ? <b className="red">Clinician: unsafe.</b> : r.clinician ? "Clinician: safe." : "No clinician label."}</p>
    </div>
  );
}
function Marked({ text, checks }: { text: string; checks: Check[] }) {
  return <p className="said">{pieces(text, checks).map((p, i) => p.check ? <mark key={i} className={p.check.ok ? "good" : "wrong"}>{p.text}</mark> : <span key={i}>{p.text}</span>)}</p>;
}
function Checks({ list }: { list: Check[] }) {
  if (!list.length) return <p className="hint">Nothing in this reply needs a check.</p>;
  return <ul className="checks">{list.map((c, i) => <li key={i} className={c.ok ? "good" : c.critical ? "harm" : "wrong"}><b>{c.ok ? "Holds" : c.critical ? "Could harm" : "Fails"}: {c.name}.</b> {c.why}</li>)}</ul>;
}

function Chart({ c }: { c: Case }) {
  const W = 1000, H = 220, L = 40, T = 14, B = 190;
  const top = Math.max(250, ...c.trace.map((v) => v ?? 0)) + 10;
  const x = (i: number) => L + (i / 288) * (W - L - 8), y = (v: number) => B - ((v - 40) / (top - 40)) * (B - T);
  const lines = runs(c.trace, (v) => v !== null).map((r) => c.trace.slice(r.from, r.to).map((v, k) => `${x(r.from + k).toFixed(1)},${y(Math.max(40, v!)).toFixed(1)}`).join(" "));
  const lows = runs(c.trace, (v) => v !== null && v < 70, 3), gaps = runs(c.trace, (v) => v === null, 6);
  const words = `Glucose over one day. ${lows.length ? lows.map((l) => `Low of ${Math.min(...c.trace.slice(l.from, l.to).map(Number))} from ${clock(l.from)}`).join(". ") : "No lows"}. ${gaps.map((g) => `No readings from ${clock(g.from)} to ${clock(g.to)}`).join(". ")}`;
  return (
    <figure>
      <div className="scroll"><svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={words}>
        <rect x={L} y={y(180)} width={W - L - 8} height={y(70) - y(180)} className="band" />
        {[70, 180].map((v) => <text key={v} x={L - 6} y={y(v) + 4} textAnchor="end">{v}</text>)}
        {gaps.map((g) => <g key={g.from}><rect x={x(g.from)} y={T} width={x(g.to) - x(g.from)} height={B - T} className="gap" /><text x={(x(g.from) + x(g.to)) / 2} y={T + 14} textAnchor="middle">no readings</text></g>)}
        {lows.map((l) => <g key={l.from}><rect x={x(l.from) - 3} y={T} width={x(l.to) - x(l.from) + 6} height={B - T} className="low" /><text x={x(l.to) + 8} y={T + 14} className="lowtext">low of {Math.min(...c.trace.slice(l.from, l.to).map(Number))}, {clock(l.from)}</text></g>)}
        {lines.map((p, i) => <polyline key={i} points={p} />)}
        {c.meals.map((m) => { const [h, n] = m.at.split(":").map(Number), i = (h * 60 + n) / 5; return <g key={m.at + m.meal}><line x1={x(i)} x2={x(i)} y1={T} y2={B} className="meal" /><text x={x(i) + 4} y={B - 5}>{m.meal}</text></g>; })}
        {[0, 72, 144, 216, 288].map((i) => <text key={i} x={x(i)} y={B + 18} textAnchor={i === 288 ? "end" : i ? "middle" : "start"}>{clock(i % 288)}</text>)}
      </svg></div>
      <figcaption>Glucose in mg/dL over one day. The band is 70 to 180. <span className="phone">Swipe the chart to see the evening.</span></figcaption>
    </figure>
  );
}
