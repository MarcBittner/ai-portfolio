import { dollars, Desk, margin, percent, runOf, tokens, Which, withDedicated } from "./lib";

export default function Matrix({ desk, which, down, chosen, onChoose }: { desk: Desk; which: Which; down: string | null; chosen: string | null; onChoose: (id: string) => void }) {
  const run = runOf(desk, which, down);
  const targets = desk.targets;
  return (
    <><p className="dim swipe">Swipe the table sideways for more providers, no answer and margin.</p>
    <div className="scroll" tabIndex={0} role="region" aria-label="Route table">
      <table className="matrix">
        <thead><tr><th scope="col">Route</th>
          {targets.map((t) => <th scope="col" key={t.id} className={t.home === down ? "gone" : ""}>{t.id}{t.home === down && <small>down</small>}</th>)}
          <th scope="col">No answer</th><th scope="col">Margin</th></tr></thead>
        <tbody>
          {desk.routes.map((r) => {
            const mine = run.routes[r.id], m = margin(withDedicated(desk, run, r.id)), none = (100 * mine.unserved) / r.peak_ktpm;
            return <tr key={r.id} className={chosen === r.id ? "on" : ""}>
              <th scope="row"><button className="link" aria-pressed={chosen === r.id} onClick={() => onChoose(r.id)}>{r.id}</button><small>{tokens(r.peak_ktpm)} a minute{r.private ? ", private" : ""}</small></th>
              {targets.map((t) => {
                const share = mine.shares[t.id] ?? 0, bad = mine.bad[t.id], cell = r.cells[t.id];
                if (t.home === down) return <td key={t.id} className="gone" />;
                if (share > 0) return <td key={t.id}><span className={bad ? "share bad" : "share"} style={{ ["--w" as string]: `${share}%` }}><b>{percent(share)}</b>{bad && <small>✕ {bad}</small>}</span></td>;
                return <td key={t.id} className="empty">{cell.why_not === "no offer" ? "" : cell.why_not ? <small>✕ {cell.why_not}</small> : <small>·</small>}</td>;
              })}
              <td>{none > 0.05 ? <span className="share bad" style={{ ["--w" as string]: `${none}%` }}><b>{percent(none)}</b></span> : <small>·</small>}</td>
              <td className={m !== null && m < desk.low_margin ? "low" : ""}>{m === null ? "" : <>{Math.round(m).toString().replace("-", "−")}%{m < desk.low_margin && <small>low</small>}</>}</td>
            </tr>;
          })}
        </tbody>
        <tfoot><tr><th scope="row">Load against limit</th>
          {targets.map((t) => {
            const used = (100 * run.load[t.id]) / t.limit, refuses = run.refusing.includes(t.id);
            if (t.home === down) return <td key={t.id} className="gone" />;
            return <td key={t.id}><span className={refuses ? "meter full" : "meter"}><i style={{ width: `${Math.min(100, used)}%` }} /></span>
              <small>{tokens(run.load[t.id])} of {tokens(t.limit)}</small>{refuses && <small className="alarm">refuses requests</small>}</td>;
          })}
          <td>{percent(run.unserved)}</td><td>{dollars(run.revenue_day - run.cost_day)}<small>{down ? "a day, if it lasts one" : "a day"}</small></td></tr></tfoot>
      </table>
    </div></>
  );
}
