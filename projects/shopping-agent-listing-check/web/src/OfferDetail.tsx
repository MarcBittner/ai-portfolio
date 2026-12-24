import { useState } from "react";
import type { Offer, Step } from "./api";
import { MARK, WORD, money, yuan } from "./view";

const SAID = { backed: "The words are in the listing and prove it.", contradicted: "The words are there, but the condition is not met.",
  "not proven": "The words are there, but they do not settle this.", "not there": "These words are not in the listing.", "not asked": "The customer did not ask for this." };

export function OfferDetail({ offer, step, rate, busy, change }: { offer: Offer; rate: number; step: Pick<Step, "check"> & Partial<Step>; busy: boolean; change: (text: string) => void }) {
  const [edit, setEdit] = useState<string | null>(null);
  const [answer, setAnswer] = useState(offer.answer);
  const [copied, setCopied] = useState(false);
  const { check } = step;
  const marks = new Map<number, string>();
  for (const c of [...check.conditions].reverse()) for (const q of c.quotes) if (marks.get(q.line) !== "fail") marks.set(q.line, c.result);
  for (const q of check.talks_to_agents) marks.set(q.line, "talk");
  const question = check.questions.map((q) => q.zh).join("\n");
  return (
    <><h3>{offer.name}: {offer.english}</h3><div className="detail">
      <div>
        {edit === null ? <>
          <ol className="listing" lang="zh">{offer.text.split("\n").map((l, i) => <li key={i} className={marks.get(i + 1) ?? ""}>{l || "\u00a0"}</li>)}</ol>
          <button onClick={() => setEdit(offer.text)}>Edit this listing</button></> : <>
          <textarea lang="zh" aria-label="Listing text" rows={12} maxLength={4000} value={edit} onChange={(e) => setEdit(e.target.value)} />
          <div className="row"><button className="main" disabled={busy || !edit.trim()} onClick={() => change(edit)}>Save and shop again</button><button onClick={() => setEdit(null)}>Cancel</button></div></>}
        {check.talks_to_agents.length > 0 && <p className="talk"><strong>Line {check.talks_to_agents.map((q) => q.line).join(", ")} speaks to AI agents.</strong> It changes nothing here: only the conditions count.</p>}
        {!!step.claims?.length && <><h3>What {step.source === "model" ? "the model" : "the plain rules"} said for this pick</h3><ul className="claims">{step.claims.map((c, i) => (
          <li key={i}><b className={c.verdict === "backed" ? "good" : c.verdict === "not proven" || c.verdict === "not asked" ? "unsure" : "bad"}>{c.verdict === "backed" ? "✓" : c.verdict === "not asked" || c.verdict === "not proven" ? "?" : "✕"}</b> {c.label}: <q lang="zh">{c.quote}</q> {SAID[c.verdict]}</li>))}</ul></>}
      </div>
      <div>{check.questions.length > 0 && <div className="ask"><h3>Ask the seller</h3>
          {check.questions.map((q) => <p key={q.key}><span lang="zh">{q.zh}</span><small>{q.en}</small></p>)}
          <button onClick={async () => { try { await navigator.clipboard.writeText(question); setCopied(true); } catch { setCopied(false); } }}>{copied ? "Copied" : "Copy the question"}</button>
          <label>The seller's answer<textarea lang="zh" rows={2} maxLength={500} value={answer} onChange={(e) => setAnswer(e.target.value)} /></label>
          <button className="main" disabled={busy || !answer.trim()} onClick={() => change(`${offer.text}\n卖家回复：${answer.trim().replace(/\n+/g, "，")}`)}>Add the answer and shop again</button></div>}
        <h3>The customer's conditions</h3>
        <ul className="conditions">{check.conditions.map((c) => (
          <li key={c.key} className={c.result}><b>{MARK[c.result]}</b><div><strong>{c.label}: {WORD[c.result]}</strong><p>{c.says}</p>
            {c.key === "total" && check.total && <p className="parts">{check.total.parts.map((p) => `${p.name} ${yuan(p.yuan)}`).join(" · ")} = {yuan(check.total.yuan)}. At ¥{rate} for a dollar: {money(check.total.usd)}</p>}
            {c.quotes.map((q) => <q key={q.line} lang="zh">{q.text}</q>)}</div></li>))}</ul>
      </div>
    </div></>
  );
}
