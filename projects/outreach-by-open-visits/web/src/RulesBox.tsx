import type { Board, Rules } from "./api.ts";
import { percent, swap } from "./words.ts";

export function RulesBox({ rules, board, change }: { rules: Rules; board: Board; change: (r: Rules) => void }) {
  const known = new Set(board.trades.flatMap((t) => t.shares.map((s) => s.reason)));
  const order = [...rules.order, ...[...known].filter((r) => !rules.order.includes(r))];
  return (
    <section className="rules">
      <h2>The office sets the rules</h2>
      <label>Limit for one round of texts: {rules.limit_percent}% chance of too many yes
        <input type="range" min={1} max={50} value={rules.limit_percent} onChange={(e) => change({ ...rules, limit_percent: Number(e.target.value) })} /></label>
      <label>Days between two texts
        <select value={rules.gap_days} onChange={(e) => change({ ...rules, gap_days: Number(e.target.value) })}>{[...new Set([0, 7, 14, 30, 60, 90, rules.gap_days])].sort((a, b) => a - b).map((d) => <option key={d}>{d}</option>)}</select></label>
      {board.trades.map((t) => <label key={t.trade}>Visits kept for emergencies, {t.trade}
        <select value={t.keep} onChange={(e) => change({ ...rules, keep: { ...rules.keep, [t.trade]: Number(e.target.value) } })}>{[...new Set([0, 1, 2, 3, 4, t.keep])].sort((a, b) => a - b).map((d) => <option key={d}>{d}</option>)}</select></label>)}
      <h3>Who comes first</h3>
      <ol>{order.map((r, i) => <li key={r}><span>{r}</span>
        <button className="small" disabled={i === 0} aria-label={`Move ${r} up`} onClick={() => change({ ...rules, order: swap(order, i, -1) })}>Up</button>
        <button className="small" disabled={i === order.length - 1} aria-label={`Move ${r} down`} onClick={() => change({ ...rules, order: swap(order, i, 1) })}>Down</button></li>)}</ol>
      <h3>How often they say yes</h3>
      <p className="soft">Past texts and this week's together. Few past texts mean a careful guess, so fewer go out.</p>
      <div className="scroll"><table><thead><tr><th>Reason</th><th className="n">Texts</th><th className="n">Yes</th><th className="n">Used</th></tr></thead>
        <tbody>{board.trades.flatMap((t) => t.shares.map((s) => <tr key={t.trade + s.reason}><td>{t.trade}, {s.reason}</td><td className="n">{s.texts}</td><td className="n">{s.yes}</td><td className="n">{percent(s.share)}</td></tr>))}</tbody></table></div>
    </section>
  );
}
