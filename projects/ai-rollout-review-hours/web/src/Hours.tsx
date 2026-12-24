import { useState } from "react";
import type { Loan, Review } from "./types";
import { hours, movedByLoans, targetsFor } from "./view";

interface Props {
  review: Review; busy: boolean; onLend: (l: Loan) => Promise<boolean>; onReturn: (index: number) => void; onSuggest: () => void;
}

export function Hours({ review: r, busy, onLend, onReturn, onSuggest }: Props) {
  const [who, setWho] = useState("");
  const [where, setWhere] = useState("");
  const [amount, setAmount] = useState("2");
  const [all, setAll] = useState(false);
  const lenders = r.reviewers.filter((p) => targetsFor(p, r.teams).length > 0 && p.hours > 0)
    .sort((a, b) => a.name.localeCompare(b.name));
  const targets = targetsFor(r.reviewers.find((p) => p.name === who), r.teams);
  const target = targets.find((t) => `${t.team}\n${t.area}` === where) ?? targets[0];
  const moved = movedByLoans(r.teams);
  const people = all ? r.reviewers : r.reviewers.slice(0, 6);

  return (
    <section className="panel" aria-labelledby="hours-title">
      <h2 id="hours-title">Review time</h2>
      <h3>Lend a reviewer to another team</h3>
      <form className="lend" onSubmit={(e) => { e.preventDefault(); if (target) void onLend({ reviewer: who, team: target.team, area: target.area, hours: Number(amount) }); }}>
        <label>Reviewer<select value={who} onChange={(e) => { setWho(e.target.value); setWhere(""); }}>
          <option value="">Choose</option>{lenders.map((p) => <option key={p.name}>{p.name}</option>)}</select></label>
        <label>For<select value={target ? `${target.team}\n${target.area}` : ""} disabled={!targets.length} onChange={(e) => setWhere(e.target.value)}>
          {!targets.length && <option value="">Choose a reviewer first</option>}
          {targets.map((t) => <option key={t.team + t.area} value={`${t.team}\n${t.area}`}>{t.team}: {t.area}{t.short ? ` (${hours(t.short)} short)` : ""}</option>)}
        </select></label>
        <label>Hours a week<input type="number" min="0.5" max="40" step="0.5" required value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
        <button disabled={busy || !target}>Lend hours</button>
      </form>
      <p><button className="primary" disabled={busy} onClick={onSuggest}>Find loans that cost nobody</button></p>
      <p className="small">Replaces the loans below. Covers today's code first, then lets as many teams widen as it can. No team loses hours it needs today, or its own chance to widen.</p>
      {r.loans.length === 0 ? <p>No loans.</p> : (
        <ul className="loans">{r.loans.map((l, i) => (
          <li key={`${l.reviewer}${l.team}${l.area}${i}`}><span>{l.reviewer}: {hours(l.hours)} a week to {l.team} for {l.area}</span>{" "}
            <button disabled={busy} onClick={() => onReturn(i)}>Take back</button></li>))}</ul>
      )}
      {r.loans.length > 0 && (moved.length === 0 ? <p>These loans change no advice.</p> : (
        <ul className="moved" role="status">{moved.map((t) => <li key={t.team}><strong>{t.team}</strong>: {t.advice_before_loans} → {t.advice}. {t.why}.</li>)}</ul>))}

      <h3>Who carries too much review</h3>
      <div className="scroll"><table>
        <thead><tr><th>Reviewer</th><th className="num">Load</th><th className="num">Carries</th><th className="num">Has</th><th className="num">Plan</th></tr></thead>
        <tbody>{people.map((p) => (
          <tr key={p.name}><td>{p.name}{p.only_reader_of.length > 0 && <small>only one in the team who knows {p.only_reader_of.join(", ")}</small>}</td>
            <td className={p.load_pct === null || p.load_pct > 100 ? "num bad" : "num"}>{p.load_pct === null ? "no hours" : `${p.load_pct}%`}</td>
            <td className="num">{hours(p.today)}</td><td className="num">{hours(p.hours)}</td><td className="num">{hours(p.planned)}</td></tr>))}</tbody>
      </table></div>
      {r.reviewers.length > 6 && <p><button onClick={() => setAll(!all)}>{all ? "Show the top six" : `Show all ${r.reviewers.length} reviewers`}</button></p>}
      <p className="small">Load: what they carry against the review hours they have. Carries: weekly hours a careful read of the last four weeks' reviews would take, at {r.rules.pace} lines an hour.
        Plan: weekly hours if you follow the advice and the loans above.</p>
    </section>
  );
}
