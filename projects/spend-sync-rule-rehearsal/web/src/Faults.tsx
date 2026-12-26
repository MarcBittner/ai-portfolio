import type { Cause, Summary } from "./types";
import { CAUSE, money, table, total } from "./words";

export function Faults({ sum, picked, onPick }: { sum: Summary; picked: Cause; onPick: (c: Cause) => void }) {
  const pick = (c: Cause) => {
    onPick(c);
    if (window.innerWidth < 1000) setTimeout(() => document.getElementById("rule")?.scrollIntoView({ block: "start" }), 0);
  };
  return (
    <section className="panel">
      <h2>What is wrong, and what your rules leave</h2>
      <p className="soft">Checked against the source systems, not against the rules. Press a line to see its rule.</p>
      <div className="lines head" aria-hidden="true"><span>Fault</span><span>Ledger now</span><span>With draft rules</span></div>
      {table(sum).map((r) => (
        <button key={r.cause} className={`lines ${r.cause === picked ? "picked" : ""}`} aria-pressed={r.cause === picked} onClick={() => pick(r.cause)}>
          <span><b>{CAUSE[r.cause].name}</b></span>
          <span><b>{r.now.length}</b><small>{money(total(r.now))}</small></span>
          <span className={r.then.length ? "no" : "yes"}><b>{r.then.length || "clear"}</b>{r.then.length > 0 && <small>{money(total(r.then))}</small>}{r.fresh > 0 && <small className="new">{r.fresh} new</small>}</span>
        </button>
      ))}
    </section>
  );
}
