import type { Report } from "./core/rehearse.ts";
import type { Check, Proposal } from "./core/rewrite.ts";
import type { Failure } from "./core/types.ts";

export type Draft =
  | { refused: string; source: string; note?: string }
  | { proposal: Proposal; checks: Check[]; blockers: Failure[]; source: string; note?: string };

export function RewritePanel({ draft, report: r, busy, onUse, onAsk, onClose }: { draft: Draft; report: Report; busy: boolean; onUse: () => void; onAsk: () => void; onClose: () => void }) {
  const ask = (
    <>
      <div className="actions">
        <button type="button" disabled={busy} onClick={onAsk}>Ask a model for its version</button>
        <button type="button" disabled={busy} onClick={onClose}>Close</button>
      </div>
      <p className="small">Asking a model sends the table definitions, the migrations and both SQL lists to this server and on to the model. Its draft has to pass the same checks.</p>
      {draft.note && <p role="status"><b>{draft.note}</b></p>}
    </>
  );
  if ("refused" in draft)
    return (
      <section id="rewrite" className="rewrite">
        <h2>This migration needs a person</h2>
        <p>{draft.refused}</p>
        {ask}
      </section>
    );
  const good = draft.checks.every((c) => c.ok);
  return (
    <section id="rewrite" className="rewrite">
      <h2>{good ? "A migration with a way back" : "This draft did not pass"}</h2>
      <p><span className="tag">{draft.source}</span></p>
      <p>The release only adds. What would cut off {r.from} moves to a clean-up that you run later. Not tested here: how long each statement locks a large table.</p>
      <ul className="checks">
        {draft.checks.map((c) => (
          <li key={c.id} className={c.ok ? "pass" : c.ok === false ? "fail" : "skip"}>
            <b>{c.ok ? "Passed" : c.ok === false ? "Failed" : "Not reached"}</b> {c.label}{c.detail ? <small>{c.detail}</small> : null}
          </li>
        ))}
      </ul>
      {good && <p><button type="button" className="main" disabled={busy} onClick={onUse}>Use it and rehearse again</button></p>}
      <div className="two">
        <div>
          <h3>Ships with {r.to}</h3>
          <pre>{draft.proposal.expand}</pre>
        </div>
        <div>
          <h3>Clean-up, for a later release</h3>
          <pre>{draft.proposal.contract || "-- nothing to clean up"}</pre>
        </div>
      </div>
      <h3 className="apart">Want a second version?</h3>
      {ask}
    </section>
  );
}
