import { useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { asks, axisStart, DECISION, HUBS, money, setCall, SKILLS } from "./logic";
import type { Bet, BetResult, Edit, Note, Plan, Review, Skill } from "./types";
import { CopyButton, NumberField, Range } from "./ui";

const STATE = { ok: "Yes", open: "Not yet", fail: "No" };

export function BetPage({ bet, result: r, review, plan, change, undo, standards }: {
  bet: Bet; result: BetResult; review: Review; plan: Plan; change: (edit: Edit) => void; undo: () => void; standards: string[];
}) {
  const weeks = review.rules.extension_weeks;
  const mine = review.calls[bet.id];
  const [note, setNote] = useState<Note | null>(null);
  const [busy, setBusy] = useState(false);
  const [trouble, setTrouble] = useState("");
  const turn = useRef(0);
  useEffect(() => { turn.current += 1; setNote(null); setTrouble(""); setBusy(false); }, [review]);

  const write = async () => {
    const now = ++turn.current;
    setBusy(true); setTrouble("");
    try {
      const n = await call<Note>("/api/note", { review, bet: bet.id });
      if (now === turn.current) setNote(n);
    } catch (e) {
      if (now === turn.current) setTrouble((e as ApiError).message);
    }
    if (now === turn.current) setBusy(false);
  };
  const decide = (c: "stop" | "continue" | "go" | null) => change((q) => setCall(q, bet.id, c));
  const total = r.cases + r.squad_cases;

  return (
    <>
      <p className="back"><a href="#/">Back to the gate review</a></p>
      <section className="lead">
        <p className="who">{bet.function}, {HUBS[bet.hub]} hub, {bet.stage === "labs" ? "in Labs" : "in product, first site"}. The squad asks: {asks(bet, review).toLowerCase()}.</p>
        <h1>{bet.name}: <span className={`word ${r.decision}`}>{DECISION[r.decision].toLowerCase()}</span></h1>
        <p>{r.why}</p>
        <p><b>Next:</b> {r.next}</p>
        <div className="buttons">
          {r.advice !== "continue" && mine !== "continue" && <button className="main" onClick={() => decide("continue")}>Give it more time anyway</button>}
          {r.advice === "go" && r.decision === "wait" && mine !== "go" && <button className="main" onClick={() => decide("go")}>Put it first</button>}
          {r.advice !== "stop" && mine !== "stop" && <button onClick={() => decide("stop")}>Stop it</button>}
          {mine && <button onClick={() => decide(null)}>Take the advice again</button>}
        </div>
        {r.refused && <p className="change">You put it first, but it still does not fit beside the other bets you put first.</p>}
        {mine && !r.refused && <div className="change" role="status">
          <b>What your call does to the rest</b>
          <p>{plan.change ?? "Nothing else moves. The people it holds are not needed by a bet that passed."}</p>
          {plan.hire && <p>{plan.hire}</p>}
          <button onClick={undo}>Undo the last change</button> <a href="#/">See the whole gate</a>
        </div>}
      </section>

      <section className="two">
        <div>
          <h2>The slide against the log</h2>
          <Range bet={bet} result={r} start={axisStart([bet], [r])} />
          <div className="scroll"><table className="facts"><tbody>
            <tr><th>On the slide</th><td>{bet.claimed}%</td></tr>
            <tr><th>All {total.toLocaleString("en-US")} cases in the log</th><td>{total ? `${Math.round((100 * (r.kept + r.squad_kept)) / total)}%` : "none"}</td></tr>
            <tr><th>Without the {r.squad_cases.toLocaleString("en-US")} cases the squad ran itself</th><td><b>{r.cases ? `${Math.round(100 * r.rate)}%` : "none"}</b></td></tr>
            <tr><th>Range the {r.cases.toLocaleString("en-US")} real cases allow</th><td>{r.cases ? `${Math.round(100 * r.low)}% to ${Math.round(100 * r.high)}%` : "none"}</td></tr>
            <tr><th>Bar set at the start</th><td>{bet.bar}%</td></tr>
          </tbody></table></div>
          {r.extension && <><h3>Would {weeks} more {weeks === 1 ? "week" : "weeks"} settle it?</h3><p>{r.extension}</p></>}
        </div>
        <div>
          <h2>The six checks</h2>
          <ul className="checks">{r.checks.map((c) => <li key={c.key} className={c.state}>
            <em>{STATE[c.state]}</em><div><b>{c.label}</b><span>{c.found}</span><small>Needs: {c.needs}</small></div></li>)}</ul>
          <p className="muted">{r.net >= 0 ? `Worth ${money(r.net)} a year at the low end of the range, after model cost.` : `Loses ${money(-r.net)} a year at the low end of the range.`}</p>
        </div>
      </section>

      <section>
        <h2>The message to the squad</h2>
        <p className="muted">Nothing is sent.</p>
        <button className="main" onClick={write} disabled={busy}>{busy ? "Writing…" : "Write the message"}</button>
        {trouble && <p className="bad" role="alert">{trouble}</p>}
        {note && <div className="note"><p className="source">{note.source === "model"
          ? "Written by the language model. Code checked the decision and every number in it."
          : `Written by fixed rules. ${note.why_not ?? "No language model is connected."}`}</p>
          <pre>{note.text}</pre><CopyButton text={note.text} label="Copy the message" /></div>}
      </section>

      <Told bet={bet} change={change} standards={standards} />
    </>
  );
}

function Told({ bet, change, standards }: { bet: Bet; change: (edit: Edit) => void; standards: string[] }) {
  const set = (over: Partial<Bet> | ((b: Bet) => Partial<Bet>)) =>
    change((q) => ({ ...q, bets: q.bets.map((b) => (b.id === bet.id ? { ...b, ...(typeof over === "function" ? over(b) : over) } : b)) }));
  const [owner, setOwner] = useState(bet.owner);
  useEffect(() => setOwner(bet.owner), [bet.owner]);
  return (
    <section>
      <h2>What the desk was told</h2>
      <p className="muted">Correct a value and the decision is worked out again.</p>
      <div className="fields">
        <label className="field"><span>Process owner in the business</span>
          <input maxLength={60} value={owner} placeholder="Nobody named" onChange={(e) => setOwner(e.target.value)}
            onBlur={() => owner.trim() !== bet.owner && set({ owner: owner.trim() })} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} /></label>
        <NumberField label="Bar, % of answers kept" value={bet.bar} min={1} max={99} onChange={(v) => set({ bar: v })} />
        <NumberField label="Value of a kept answer, $" value={bet.value_per_case} min={0} max={1e6} onChange={(v) => set({ value_per_case: v })} />
        <NumberField label="Cases a year at full use" value={bet.cases_per_year} min={0} max={1e8} onChange={(v) => set({ cases_per_year: v })} />
        <NumberField label="Model invoice for the log period, $" value={bet.invoice} min={0} max={1e8} onChange={(v) => set({ invoice: v })} />
        <NumberField label="People invited" value={bet.invited} min={1} max={100000} whole onChange={(v) => set({ invited: v })} />
      </div>
      <fieldset><legend>Platform standards in place</legend>
        {standards.map((s) => <label key={s}><input type="checkbox" checked={!bet.missing.includes(s)}
          onChange={(e) => { const on = e.target.checked; set((b) => ({ missing: on ? b.missing.filter((m) => m !== s) : [...b.missing.filter((m) => m !== s), s] })); }} /> {s}</label>)}</fieldset>
      <fieldset><legend>Limits</legend>
        <label><input type="checkbox" checked={bet.extension_used} onChange={(e) => set({ extension_used: e.target.checked })} /> The squad already had its extension</label>
        <label><input type="checkbox" checked={bet.in_region_only} onChange={(e) => set({ in_region_only: e.target.checked })} /> Its data may not leave the {HUBS[bet.hub]} hub</label></fieldset>
      <div className="scroll"><table><thead><tr><th>Skill</th><th>In the squad now</th><th>Person-weeks to production</th></tr></thead>
        <tbody>{(Object.keys(SKILLS) as Skill[]).map((s) => <tr key={s}><td>{SKILLS[s]}</td>
          <td><NumberField bare whole label={`${SKILLS[s]} in the squad`} value={bet.squad[s]} min={0} max={20} onChange={(v) => set((b) => ({ squad: { ...b.squad, [s]: v } }))} /></td>
          <td><NumberField bare label={`Person-weeks of ${SKILLS[s].toLowerCase()}`} value={bet.needs[s]} min={0} max={500} onChange={(v) => set((b) => ({ needs: { ...b.needs, [s]: v } }))} /></td></tr>)}</tbody></table></div>
    </section>
  );
}
