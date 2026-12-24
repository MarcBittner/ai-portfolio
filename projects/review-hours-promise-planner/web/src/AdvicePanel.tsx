import type { MouseEvent } from "react";
import type { Advice, Shift } from "./advise";
import { MAX_MOVES } from "./advise";
import type { Result } from "./simulate";
import { DAY_NAMES, type Move, moveKey, type Plan } from "./model";
import { dayOr, describe, joined } from "./note";

interface Props {
  plan: Plan; advice: Advice | null; applied: Move[]; ruledOut: string[]; busy: boolean; anyLate: boolean;
  find: () => void; apply: () => void; undo: () => void; ruleOut: (key: string) => void; allow: (key: string) => void;
  label: (key: string) => string;
}

/** The panel changes under the pointer, so the second half of a double click would press the next thing. */
const once = (f: () => void) => (e: MouseEvent) => { if (e.detail < 2) f(); };
const lines = (xs: string[]) => xs.map((s) => `${s}.`).join(" ");

/** The promises a move saves; if it saves none, the days it wins. */
function effect(plan: Plan, shifts: Shift[], result: Result): string {
  const rows = shifts.map((s) => ({ s, i: plan.promises.findIndex((x) => x.id === s.promise) }));
  const saved = rows.filter(({ s, i }) => result.promises[i].kept && (s.before === null || s.before > plan.promises[i].due));
  if (saved.length) return lines(saved.map(({ s, i }) => `${plan.promises[i].name} misses ${DAY_NAMES[plan.promises[i].due]} and lands ${dayOr(s.before)}`));
  return lines(rows.map(({ s, i }) => `${plan.promises[i].name} lands ${dayOr(s.before)}, not ${dayOr(s.after)}`));
}

export function AdvicePanel(x: Props) {
  const { plan, advice, applied } = x;
  const agreed = new Set(applied.map(moveKey));
  const ruled = x.ruledOut.length > 0 && (
    <div className="ruled">Ruled out by you: {x.ruledOut.map((k) => <button key={k} className="small" disabled={x.busy} onClick={once(() => x.allow(k))}>{x.label(k)}: allow again</button>)}</div>
  );
  if (!advice) {
    return (
      <div className="panel">
        <h2>{applied.length ? "The plan you applied" : "What to change this week"}</h2>
        {applied.length > 0 && <ul className="moves">{applied.map((m) => <li key={moveKey(m)}><b>{describe(plan, m).what}</b></li>)}</ul>}
        {applied.length > 0 && x.anyLate && <p className="bad">This plan does not keep every promise. If the week has changed since you applied it, search again. If not, tell product which ones move.</p>}
        <button className="main" onClick={once(x.find)} disabled={x.busy}>{x.busy ? "Trying plans…" : "Find the smallest fix"}</button>
        {applied.length > 0 && <button onClick={once(x.undo)}>Undo plan</button>}
        {!applied.length && <p className="quiet">Tries sets of up to {MAX_MOVES} moves: review order, sending unfinished work back, who fixes the flaky test, pairing a second approver, stopping work.
          Reading faster is not one of them.</p>}
        {ruled}
      </div>
    );
  }
  const missed = plan.promises.map((p, i) => ({ p, r: advice.result.promises[i] })).filter((y) => !y.r.kept);
  const next = new Set(advice.moves.map(moveKey));
  const dropped = applied.filter((m) => !next.has(moveKey(m)));
  const same = applied.length === advice.moves.length && !dropped.length;
  const total = plan.promises.length;
  return (
    <div className="panel">
      <h2>{!missed.length ? (advice.moves.length ? total === 1 ? "The smallest fix keeps it" : `The smallest fix keeps all ${total}` : "Nothing to fix") : `The best plan keeps ${total - missed.length} of ${total}`}</h2>
      {!same && <p className="quiet">Not applied yet: the list of promises still shows the week as it is now.</p>}
      {missed.map(({ p, r }) => (
        <p key={p.id} className="tell"><b>Tell product today:</b> {p.name} {r.held ? "goes on hold" : r.stuck ? "is stuck, nobody may approve part of it" : `lands ${dayOr(r.lands)}, not ${DAY_NAMES[p.due]}`}.</p>
      ))}
      {missed.length > 0 && plan.promises.some((p) => p.must) && missed.every(({ p }) => !p.must) && <p>Everything marked Must hold is kept.</p>}
      {missed.some(({ p }) => p.must) && <p className="bad">Marked Must hold and still missed: {joined(missed.filter(({ p }) => p.must).map(({ p }) => p.name))}. No plan tried keeps every promise marked so.</p>}
      {!advice.moves.length && missed.length > 0 && <p>{missed.some(({ r }) => r.stuck) ? "First say who may approve the stuck work, under Team, promises and the bar." : "No plan tried does better. What is left is to promise less, promise later or find more review hours."}</p>}
      <ol className="moves">
        {advice.moves.map((m, i) => {
          const d = describe(plan, m), key = moveKey(m);
          return (
            <li key={key}>
              <b>{d.what}</b>{applied.length > 0 && <span className="tag">{agreed.has(key) ? "already agreed" : "new"}</span>}
              <p>{d.cost}</p>
              <p className="without">Without it: {effect(plan, advice.without[i], advice.result)}</p>
              <button className="small" disabled={x.busy} onClick={once(() => x.ruleOut(key))}>Rule this out</button>
            </li>
          );
        })}
      </ol>
      {dropped.length > 0 && <p><b>No longer in the plan:</b> {joined(dropped.map((m) => describe(plan, m).what))}.</p>}
      {same ? <p className="ok-text">{applied.length ? "This is the plan you applied." : ""}</p>
        : <button className="main" disabled={x.busy} onClick={once(x.apply)}>Apply this plan</button>}
      {applied.length > 0 && <button disabled={x.busy} onClick={once(x.undo)}>Undo plan</button>}
      <p className="quiet">{advice.tried.toLocaleString("en-US")} plans tried{advice.exhaustive ? `: every set of up to ${MAX_MOVES} moves that do not contradict each other` : ". The queue is long, so only the moves that help most on their own were combined"}.</p>
      {ruled}
    </div>
  );
}
