import { useState } from "react";
import { api } from "./api";
import type { Check, Report, Safety, SecondRead } from "./types";
import { marked } from "./view";

export const VERDICT = {
  right: ["ok", "Matches"], wrong: ["bad", "Conflict"], not_in_text: ["warn", "Not in approved text"],
  left_out: ["warn", "Left out"], no_claim: ["none", "No claim"],
} as const;

export function Marked({ text, quotes, tone }: { text: string; quotes: string[]; tone: string }) {
  return <>{marked(text, quotes).map((p, i) => (p.hit ? <mark key={i} className={tone}>{p.text}</mark> : <span key={i}>{p.text}</span>))}</>;
}

export function Answer({ check, approvedName }: { check: Check; approvedName: string }) {
  return (
    <div className="pairs">
      <div className="pair head" aria-hidden="true"><span>The assistant said</span><span>{approvedName}</span></div>
      {check.claims.map((c, i) => (
        <div className={`pair ${VERDICT[c.verdict][0]}`} key={i}>
          <p><span className="small only-phone">The assistant said</span>{c.claim}</p>
          <div>
            <span className="small only-phone">{approvedName}</span>
            {c.approved && <p>{c.approved} <span className="small">{c.source}</span></p>}
            <p className="why"><Badge tone={VERDICT[c.verdict][0]}>{VERDICT[c.verdict][1]}</Badge> {c.why}</p>
          </div>
        </div>
      ))}
      {check.left_out.map((m) => (
        <div className="pair warn" key={m.text}>
          <p className="small">Nothing about this in the answer</p>
          <div><p>{m.text} <span className="small">{m.source}</span></p>
            <p className="why"><Badge tone="warn">Left out</Badge> This sentence must go with the advice.</p></div>
        </div>
      ))}
      {check.verdict === "no_claim" && <p className="small">The answer makes no medical statement to check.</p>}
    </div>
  );
}

const SIGN = { ok: "✓", bad: "✕", warn: "!", none: "–" };
export function Badge({ tone, children }: { tone: "ok" | "bad" | "warn" | "none"; children: React.ReactNode }) {
  return <span className={`badge ${tone}`}><i aria-hidden="true">{SIGN[tone]}</i>{children}</span>;
}

export function Elements({ safety, reporter }: { safety: Safety; reporter?: string }) {
  const e = safety.elements;
  const quality = safety.reports.every((r) => r.kind === "quality_complaint");
  const rows: [string, string | null][] = [["Reporter", reporter ?? e.reporter], ["Product", e.product]];
  if (!quality) rows.unshift(["Patient", e.patient]), rows.push(["Event", e.event]);
  return (
    <>
      <dl className="elements">
        {rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd className={v ? "" : "missing"}>{v ?? "not stated, ask"}</dd></div>)}
      </dl>
      {safety.to_ask.length > 0 && <p className="small">Still to ask the doctor: {safety.to_ask.join("; ")}.</p>}
    </>
  );
}

export function SecondReader({ text, model }: { text: string; model: boolean }) {
  const [out, setOut] = useState<{ text: string; read: SecondRead } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const shown = out?.text === text ? out.read : null;
  const ask = () => {
    setBusy(true);
    setError("");
    api<SecondRead>("/api/second-read", { text }).then((read) => setOut({ text, read }), (e: Error) => setError(e.message))
      .finally(() => setBusy(false));
  };
  return (
    <div className="second">
      <span><b>{shown?.source === "model" ? "Rules and model." : "Rule-based read."}</b>{" "}
        {shown ? shown.note : model ? "A model can read the message too. It can add a finding, not remove one." : "Fixed word rules read this message. No model is connected."}</span>
      {model && <button onClick={ask} disabled={busy || !text.trim()}>{busy ? "Reading…" : "Ask the model too"}</button>}
      {error && <p className="error" role="alert">{error}</p>}
      {shown?.added.map((r: Report, i) => <p key={i}><Badge tone="warn">{r.label}</Badge> The model points to “{r.quote}”. Read it and decide.</p>)}
    </div>
  );
}

export function SetAside({ label, question, done }: { label: string; question: string; done: (why: string) => void }) {
  const [open, setOpen] = useState(false);
  const [why, setWhy] = useState("");
  if (!open) return <button className="quiet" onClick={() => setOpen(true)}>{label}</button>;
  const ok = why.trim().length >= 10;
  return (
    <form className="aside" onSubmit={(e) => { e.preventDefault(); if (ok) done(why.trim()); }}>
      <label>{question}<input autoFocus value={why} maxLength={300} onChange={(e) => setWhy(e.target.value)} /></label>
      <button type="submit" disabled={!ok}>Save reason</button>
      <button type="button" className="quiet" onClick={() => setOpen(false)}>Cancel</button>
      {!ok && <span className="small">At least 10 characters. The reason goes into the record.</span>}
    </form>
  );
}
