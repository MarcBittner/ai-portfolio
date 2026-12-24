import { useEffect, useRef, useState } from "react";
import type { Advice } from "./model/advise";
import type { News } from "./model/news";
import { plural, sameMove, type Outcome } from "./model/plan";
import { moveText, num, reasonText } from "./model/words";
import { MOST_MOVED, type Move, type Quarter } from "./model/types";

const KINDS: [Move["kind"], string][] = [
  ["people", "Move engineers"], ["agents", "Let agents write ordinary code"], ["stop", "Stop a launch"],
  ["narrow", "Use narrower wording"], ["first", "Put a launch first in every line"],
];

const ships = (q: Quarter, o: Outcome) => `${o.shipped} of ${q.launches.filter((l) => l.reach > 0).length}`;

function TryOne({ q, act }: { q: Quarter; act: (m: Move) => void }) {
  const [kind, setKind] = useState<Move["kind"]>("people");
  const [launch, setLaunch] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [count, setCount] = useState(2);
  const team = (v: string, i: number) => (q.teams.some((t) => t.id === v) ? v : (q.teams[Math.min(i, q.teams.length - 1)]?.id ?? ""));
  const which = q.launches.some((l) => l.id === launch) ? launch : q.launches[0].id;
  const a = team(from, 2);
  const b = team(to, 1);
  const move: Move = kind === "people" ? { kind, from: a, to: b, count } : kind === "agents" ? { kind, team: b } : { kind, launch: which };
  const teams = (label: string, v: string, set: (s: string) => void) => (
    <label>{label}<select value={v} onChange={(e) => set(e.target.value)}>{q.teams.map((t) => <option key={t.id}>{t.id}</option>)}</select></label>
  );
  return (
    <form className="row" onSubmit={(e) => { e.preventDefault(); act(move); }}>
      <label>Change<select value={kind} onChange={(e) => setKind(e.target.value as Move["kind"])}>{KINDS.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
      {kind === "people" && <>
        <label>Engineers<select value={count} onChange={(e) => setCount(Number(e.target.value))}>{Array.from({ length: MOST_MOVED }, (_, i) => i + 1).map((n) => <option key={n}>{n}</option>)}</select></label>
        {teams("From", a, setFrom)}
      </>}
      {kind === "people" || kind === "agents" ? teams(kind === "people" ? "To" : "Team", b, setTo) : (
        <label>Launch<select value={which} onChange={(e) => setLaunch(e.target.value)}>{q.launches.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}</select></label>
      )}
      <button type="submit">Try it</button>
    </form>
  );
}

export type Said = { ok: boolean; title: string; text: string } | null;

export function Decide(p: {
  q: Quarter; moves: Move[]; now: Outcome; said: Said; advice: Advice | null; busy: boolean; holds: number;
  news: News[]; heard: string[]; repairing: boolean;
  act: (m: Move) => void; drop: (m: Move) => void; find: () => void; use: () => void; hear: (n: News) => void;
}) {
  const { q, moves, now, advice } = p;
  const same = advice && advice.moves.length === moves.length && advice.moves.every((m) => moves.some((x) => sameMove(x, m)));
  const saidAt = useRef<HTMLParagraphElement>(null);
  const adviceAt = useRef<HTMLDivElement>(null);
  // The buttons that lead here can be a screen away, above all on a phone.
  useEffect(() => { if (p.said) saidAt.current?.scrollIntoView({ block: "nearest" }); }, [p.said]);
  useEffect(() => { if (advice) adviceAt.current?.scrollIntoView({ block: "start" }); }, [advice]);
  return (
    <section className="card">
      <h2>What do you decide?</h2>
      <TryOne q={q} act={p.act} />
      {p.said && <p ref={saidAt} className={p.said.ok ? "said" : "said no"} role="status"><b>{p.said.title}.</b> {p.said.text}</p>}
      <p className="row">
        <button className="primary" disabled={p.busy} onClick={p.find}>{p.busy ? "Trying the combinations" : p.repairing ? "Check and repair the plan" : "Find the best plan"}</button>
        <span className="quiet">{p.repairing ? "Searches again. Between equal plans it keeps what you decided." : `Tries combinations of up to ${plural(q.maxMoves, "change")}. A team takes one.`}</span>
      </p>

      {advice && (
        <div className="advice" ref={adviceAt}>
          {same && !moves.length ? <h3>Change nothing. No plan does better.</h3>
            : same ? <h3>Your plan is still the best one.</h3>
            : <h3>{ships(q, advice.result)} launches ship, {num(advice.result.helped)} members helped a month</h3>}
          {advice.mustMissed.length > 0 && <p className="said no">No plan within {plural(q.maxMoves, "change")} ships {advice.mustMissed.join(", ")} in the quarter.</p>}
          <ol>{advice.reasons.map((r) => (
            <li key={JSON.stringify(r.move)}><b>{moveText(q, r.move)}.</b> {moves.some((m) => sameMove(m, r.move)) && !same && <em>Kept. </em>}{reasonText(q, r)}</li>
          ))}</ol>
          {moves.filter((m) => !advice.moves.some((a) => sameMove(a, m))).map((m) => <p key={JSON.stringify(m)}><b>Taken back:</b> {moveText(q, m)}.</p>)}
          <div className="scroll">
            <table>
              <thead><tr><th>If you only</th><th>Launches</th><th>Members helped</th></tr></thead>
              <tbody>
                {([["people", "move engineers"], ["agents", "add agents"], ["stop", "stop launches"]] as const).map(([k, t]) => (
                  <tr key={k}><td>{t}{advice.only[k].moves.length ? "" : " (nothing helps)"}</td><td>{ships(q, advice.only[k])}</td><td>{num(advice.only[k].helped)}</td></tr>
                ))}
                <tr className="best"><td>follow this plan</td><td>{ships(q, advice.result)}</td><td>{num(advice.result.helped)}</td></tr>
              </tbody>
            </table>
          </div>
          <p className="quiet">{num(advice.checked)} plans tried{advice.exact ? ", every combination the rules allow" : ". The list is too long to try all, so a better one may exist"}.</p>
          {!same && <button className="primary" onClick={p.use}>Use this plan</button>}
        </div>
      )}

      <h3>Decided so far</h3>
      {moves.length === 0 ? <p className="quiet">Nothing yet. The dates above are what happens if you leave the quarter alone.</p> : (
        <ul className="moves">
          {moves.map((m) => {
            const bad = now.refused.find((r) => sameMove(r.move, m));
            return (
              <li key={JSON.stringify(m)}>
                <span>{moveText(q, m)}{bad && <small className="out">No longer possible: {bad.why}</small>}</span>
                <button onClick={() => p.drop(m)} aria-label={`Take back: ${moveText(q, m)}`}>Take back</button>
              </li>
            );
          })}
        </ul>
      )}
      {now.shipped > 0 && <p className="quiet">{p.holds >= 100 ? "The same launches ship even if build work takes twice as long." : p.holds > q.overrun ? `The same launches still ship if build work runs ${p.holds}% over, not ${q.overrun}%.` : q.overrun <= 95 && `No slack: if build work runs ${q.overrun + 5}% over, a launch is lost.`}</p>}

      <h3>Then something happens</h3>
      <div className="row">{p.news.map((n) => <button key={n.id} disabled={p.heard.includes(n.id)} onClick={() => p.hear(n)}>{n.button}</button>)}</div>
    </section>
  );
}

