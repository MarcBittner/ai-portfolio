import { useState } from "react";
import type { Answer, AreaRow } from "./types.ts";
import { days, wouldTake, worked } from "./words.ts";

/** Expected days of repair per area on one scale, with the limit as a line. */
function Bar({ r, limit, top }: { r: AreaRow; limit: number; top: number }) {
  return (
    <span className="bar" aria-hidden="true">
      <i className={r.word ? "ok" : "over"} style={{ width: `${Math.min(100, (r.days / top) * 100)}%` }} />
      <u style={{ left: `${Math.min(100, (limit / top) * 100)}%` }} />
    </span>
  );
}

export function Trust({ a, limit, version, busy, onLimit }: { a: Answer; limit: number; version: string; busy: boolean; onLimit: (n: number) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const top = Math.max(limit * 1.25, ...a.areas.map((r) => r.days)) || 1;
  return (
    <section id="trust">
      <h2>How far the word of agent version {version} goes</h2>
      <p className="text">
        Expected days of repair when a change leaves without a person. The line is your limit. Press an area to see the arithmetic.
      </p>
      <label className="limit">
        Your limit for one change, in days of repair
        <select value={limit} disabled={busy} onChange={(e) => onLimit(Number(e.target.value))}>
          {[...new Set([0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1, 2, 4, limit])].sort((x, y) => x - y).map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
      </label>
      <ul className="areas">
        {a.areas.map((r) => (
          <li key={r.name} className={r.word ? "ok" : "over"}>
            <button className="area" aria-expanded={open === r.name} onClick={() => setOpen(open === r.name ? null : r.name)}>
              <b>{r.name}</b>
              <small>{r.caught + r.missed ? `missed ${r.missed} of ${r.caught + r.missed} defects` : "no record with this version"}</small>
            </button>
            <Bar r={r} limit={limit} top={top} />
            <span className="num">{days(r.days)} days</span>
            <span className="take">{wouldTake(r)}</span>
            {open === r.name && <ol className="worked">{worked(r).map((l) => <li key={l}>{l}</li>)}</ol>}
          </li>
        ))}
      </ul>
      {a.young > 0 && <p className="fine">{a.young} past changes are left out: they shipped less than 28 days ago, too soon to call them clean.</p>}
    </section>
  );
}
