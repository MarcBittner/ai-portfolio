import { useEffect, useRef, useState } from "react";
import { propose, type Judged, type Order, type Proposal, type Write } from "./api.ts";
import { count } from "./words.ts";

/** An agent proposes, code decides. A change of the tables or readings makes the list old, so it is asked again. */
export function WriteBack({ order, written, write }: { order: Order; written: Write[]; write: (w: Write[]) => void }) {
  const [got, setGot] = useState<{ order: Order; p: Proposal } | null>(null);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const current = useRef(order);
  current.current = order;
  const old = got && got.order !== order;
  useEffect(() => setError(""), [order]);

  const ask = async () => {
    setAsking(true); setError("");
    try { const p = await propose(order); if (current.current === order) setGot({ order, p }); }
    catch (e) { setError((e as Error).message); }
    finally { setAsking(false); }
  };
  const proved = got && !old ? got.p.writes.filter((w) => w.ok) : [];
  const refused = got && !old ? got.p.writes.filter((w) => !w.ok) : [];
  return (
    <section className="write" aria-label="Write back">
      <h2>What an agent would write back</h2>
      <p>An agent proposes changes to the source systems. A change goes through only when the system of record proves it and the firm agrees afterwards.</p>
      {written.length > 0 && <p className="mended" role="status">{count(written.length, "proved change")} written to this page's copy of the CRM.</p>}
      {old && <p className="small">Something changed since the last list. Ask again.</p>}
      <p className="acts"><button className={proved.length ? "quiet" : "go"} onClick={ask} disabled={asking}>{asking ? "Waiting for the agent…" : got ? "Ask the agent again" : "Ask the agent for its changes"}</button>
        {proved.length > 0 && <button className="go" onClick={() => { write(proved.map(({ system, id, field, value, why }) => ({ system, id, field, value, why }))); setGot(null); }}>Write the proved changes</button>}</p>
      {error && <p className="bad" role="alert">{error}</p>}
      {got && !old && <>
        <p className="small">{got.p.source === "model" ? "Proposed by the connected model." : got.p.source === "rules" ? `${got.p.why} These come from simple rules that make two numbers equal.` : "The systems agree, so there is nothing to change."}</p>
        {refused.length > 0 && <><h3>Refused: {refused.length}</h3><List writes={refused} /></>}
        {proved.length > 0 && <><h3>Proved: {proved.length}</h3><List writes={proved} /></>}
      </>}
    </section>
  );
}

const List = ({ writes }: { writes: Judged[] }) => (
  <ul>{writes.map((w, i) => (
    <li key={i} className={w.ok ? "ok" : "no"}>{w.firm && <span>{w.firm}</span>}<code>{w.system} {w.id}: {w.field} = {w.value || "empty"}</code>
      {w.why && <span className="said">Agent: {w.why}</span>}{!w.ok && <b>{w.reason}</b>}</li>))}</ul>
);
