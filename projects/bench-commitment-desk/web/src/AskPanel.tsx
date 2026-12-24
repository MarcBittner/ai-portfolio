import { useState } from "react";
import type { Answer, Engagement, OptionKey, Unlock } from "./types";
import { day, missing, money, optionName, VERDICT } from "./view";

export default function AskPanel({ ask, answer, option, setOption, onCommit, onUnlock, unlock, onEdit, onRetry, busy }: {
  ask: Engagement; answer?: Answer; option: OptionKey; setOption: (o: OptionKey) => void; busy: string;
  onCommit: (agreed: string[]) => void; onUnlock: () => void; unlock?: Unlock; onEdit: () => void; onRetry?: () => void;
}) {
  const [agreed, setAgreed] = useState<string[]>([]);
  const [copied, setCopied] = useState(false);
  const chosen = answer?.options.find((o) => o.key === option);
  const waiting = chosen ? missing(chosen, agreed) : [];
  const copy = async () => {
    try { await navigator.clipboard.writeText(answer?.reply ?? ""); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { /* the text can be selected by hand */ }
  };
  return (
    <section className="card answer" aria-busy={!answer && !onRetry}>
      <p className="from">{ask.requested_by || "Ask"} wants {ask.customer}: {ask.title} by {day(ask.due)}
        {ask.requested_owner && `, with ${ask.requested_owner}`}. Worth {money(ask.value)}. <button className="link" onClick={onEdit}>Change the ask</button></p>
      {!answer && !onRetry && <h2>Working out who could do it…</h2>}
      {!answer && onRetry && <><h2>This ask could not be checked.</h2><button className="primary" onClick={onRetry}>Check again</button></>}
      {answer && <h2><span className={`verdict ${answer.verdict}`}>{VERDICT[answer.verdict]}</span> {answer.headline}</h2>}
      {answer && answer.options.length > 0 && (
        <div className="scroll">
          <table className="options">
            <thead><tr><td />{answer.options.map((o) => (
              <th key={o.key} className={o.key === option ? "on" : ""}>
                <button aria-pressed={o.key === option} onClick={() => setOption(o.key)}>{optionName(o.key, ask.requested_owner)}</button>
                <small className="brief">{!o.ask.finish ? "never ready" : o.on_time ? "on time" : "late"}, {o.broken.length ? `breaks ${o.broken.length}` : "breaks none"}</small></th>))}</tr></thead>
            <tbody>
              <tr><th>Ask is ready</th>{answer.options.map((o) => <td key={o.key} className={o.key === option ? "on" : ""}>
                {o.ask.finish ? day(o.ask.finish) : "Never"} <b className={o.on_time ? "good" : "bad"}>{o.on_time ? "✓ on time" : o.ask.date_type === "renewal" && o.ask.lands_on ? `✕ for ${day(o.ask.lands_on)}` : "✕ late"}</b></td>)}</tr>
              <tr><th>Promised dates it breaks</th>{answer.options.map((o) => <td key={o.key} className={o.key === option ? "on" : ""}>
                {o.broken.length === 0 ? <b className="good">✓ none</b> : o.broken.map((b) => <div key={b.id}><b className="bad">✕ {b.label}</b> {day(b.due)} → {day(b.lands_on)}</div>)}</td>)}</tr>
              <tr><th>What has to move</th>{answer.options.map((o) => <td key={o.key} className={o.key === option ? "on" : ""}>
                {o.changes.map((c) => <div key={c.text}>{c.text}</div>)}
                {o.slipped.map((s) => <div key={s.id}>{s.label} slips to {day(s.finish)}. {s.why}.</div>)}
                {!o.changes.length && !o.slipped.length && (o.broken.length ? "the promised dates above" : "nothing")}</td>)}</tr>
              <tr><th>Who does the ask</th>{answer.options.map((o) => <td key={o.key} className={o.key === option ? "on" : ""}>
                {o.ask.packages.map((p) => <div key={p.name}>{p.name}: <b>{p.owner}</b></div>)}</td>)}</tr>
              <tr><th>Cost of delays to other work</th>{answer.options.map((o) => <td key={o.key} className={o.key === option ? "on" : ""}>{money(o.added_cost)}</td>)}</tr>
              <tr><th>Loses its last spare week</th>{answer.options.map((o) => <td key={o.key} className={o.key === option ? "on" : ""}>{o.thin.join(", ") || "none"}</td>)}</tr>
            </tbody>
          </table>
        </div>)}
      {chosen && chosen.broken.length > 0 && (
        <fieldset><legend>This plan breaks a promise. Commit only when each customer has agreed.</legend>
          {chosen.broken.map((b) => (
            <label key={b.id}><input type="checkbox" checked={agreed.includes(b.id)} disabled={!b.lands_on}
              onChange={(e) => setAgreed(e.target.checked ? [...agreed, b.id] : agreed.filter((x) => x !== b.id))} />
              {b.label} has agreed to {day(b.lands_on)}</label>))}
        </fieldset>)}
      {answer && (
        <div className="row">
          {chosen && <button className="primary" disabled={!!busy || waiting.length > 0 || !chosen.ask.finish} onClick={() => onCommit(agreed)}>
            {chosen.on_time ? "Commit this plan" : `Commit for ${day(chosen.ask.lands_on)}`}</button>}
          {!["yes", "yes_if"].includes(answer.verdict) && <button disabled={!!busy} onClick={onUnlock}>{busy === "unlock" ? "Trying hires, training and less scope…" : "What would make this a yes?"}</button>}
          <span className="note">{answer.tried.toLocaleString("en-US")} staffing plans checked</span>
        </div>)}
      {unlock && (
        <div className="found"><b>{unlock.levers.length ? "Any one of these makes it a yes:" : "No single hire, training or scope cut up to half makes this a yes."}</b>
          <ul>{unlock.levers.map((l) => <li key={l.text}>{l.text}</li>)}</ul>
          {!unlock.complete && <p className="note">Stopped at the time limit, so there may be more.</p>}</div>)}
      {answer?.reply && (
        <details><summary>Reply to {ask.requested_by || "the requester"}</summary><pre>{answer.reply}</pre>
          <button onClick={copy}>{copied ? "Copied" : "Copy reply"}</button></details>)}
    </section>
  );
}
