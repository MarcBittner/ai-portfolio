import { useState } from "react";
import type { Cause, Order, Result } from "./api.ts";
import { Copy } from "./Copy.tsx";
import { bars, count, fieldsOf, NAMES, notice, usd } from "./words.ts";

const READING: Record<string, string> = { layer_period: "period", layer_currency: "currency" };

/** From one system's total to the next, one cause after another. */
export function Bridge({ now, order, read }: { now: Result; order: Order; read: (id: string) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const crm = now.causes.filter((c) => c.leg === "crm"), ledger = now.causes.filter((c) => c.leg === "ledger");
  const legs = [
    { title: "From the CRM to billing", from: "CRM", to: "Billing", start: now.totals.crm, end: now.totals.billing, causes: crm },
    { title: "From billing to the ledger", from: "Billing", to: "Ledger", start: now.totals.billing, end: now.totals.ledger, causes: ledger },
  ];
  return (
    <section className="bridge" aria-label="Why the numbers differ">
      <h2>Why the numbers differ</h2>
      {order.reads.length > 0 && <p className="mended">Corrected in the data layer: {order.reads.map((r) => (
        <span key={r}>{r === "period" ? "yearly prices" : "currency"} <button className="link" onClick={() => read(r)}>Undo<span className="sr"> {r}</span></button> </span>))}</p>}
      {legs.map((l) => {
        const all = bars(l.start, l.causes), low = Math.min(l.start, l.end, ...all.map((b) => b.from)), high = Math.max(l.start, l.end, ...all.map((b) => b.to));
        const room = (high - low) * 0.08 || 1, scale = (n: number) => (100 * (n - low + room)) / (high - low + 2 * room);
        return (
          <div key={l.title} className="leg">
            <h3>{l.title}</h3>
            <div className="end"><span>{l.from} says</span><b>{usd(l.start)}</b></div>
            {!l.causes.length && <p className="same">Each firm agrees.</p>}
            {l.causes.map((c, i) => (
              <CauseRow key={c.id} c={c} bar={{ left: scale(all[i].from), width: Math.max(scale(all[i].to) - scale(all[i].from), 0.6) }} open={open === c.id}
                toggle={() => setOpen(open === c.id ? null : c.id)} now={order.now} read={READING[c.id] ? () => { setOpen(null); read(READING[c.id]); } : undefined} />
            ))}
            <div className="end"><span>{l.to} says</span><b>{usd(l.end)}</b></div>
          </div>
        );
      })}
    </section>
  );
}

interface RowProps { c: Cause; bar: { left: number; width: number }; open: boolean; toggle: () => void; now: string; read?: () => void }

function CauseRow({ c, bar, open, toggle, now, read }: RowProps) {
  const late = c.firms.filter((f) => f.escalate).length;
  return (
    <article className={open ? "cause open" : "cause"}>
      <button className="head" aria-expanded={open} onClick={toggle}>
        <span className="t">{c.title}</span>
        <span className="amount">{usd(c.amount, true)}</span>
        <span className="track" aria-hidden="true"><i className={c.amount < 0 ? "loss" : "gain"} style={{ left: `${bar.left}%`, width: `${bar.width}%` }} /></span>
        <span className="meta">{count(c.firms.length, "firm")}. {read ? "Our own mistake." : `${c.owner} must act.`}{late > 0 && <b> {count(late, "notice")} past the deadline.</b>}</span>
      </button>
      {read && <button className="go" onClick={read}>Correct in the data layer</button>}
      {open && <Firms c={c} now={now} ours={!!read} />}
    </article>
  );
}

function Firms({ c, now, ours }: { c: Cause; now: string; ours: boolean }) {
  const fields = fieldsOf(c.id);
  const zero = c.firms.some((f) => !f.amount && fields.length);
  const text = ours ? "" : notice(c, now);
  return (
    <div className="firms">
      <div className="scroll"><table>
        <thead><tr><th>Firm</th>{fields.map((f) => <th key={f}>{NAMES[f]}<br /><small>CRM / billing</small></th>)}{!fields.length && <th>What we know</th>}<th className="n">A month</th></tr></thead>
        <tbody>{c.firms.map((f) => (
          <tr key={f.id}><td>{f.firm}<br /><small>{f.id}</small></td>
            {fields.map((k) => <td key={k} className={f.crm[k] !== f.billing[k] ? "diff" : undefined}>{f.crm[k] || "none"} / {f.billing[k] || "none"}</td>)}
            {!fields.length && <td>{f.note || (c.id === "not_billed" ? "Active in the CRM, no billing record." : "Billed, no CRM account.")}</td>}
            <td className="n">{usd(f.amount, true)}</td></tr>))}</tbody>
      </table></div>
      {zero && <p className="small">Some amounts did not move, because other differences on the same firm balance them. The fields are still wrong.</p>}
      {c.id === "layer_period" && <p className="small">Both systems hold the same yearly price. Our reading took it for a monthly one. No source system has to change.</p>}
      {c.id === "layer_currency" && <p className="small">Both systems hold the same price in local currency. Our reading added it up as US dollars.</p>}
      {c.firms.filter((f) => f.sent).map((f) => <p key={f.id} className={f.escalate ? "small esc" : "small"}>
        {f.firm}: notice sent {f.sent}, {count(f.days!, "day")} ago. The contract gives {c.fix_days}. {f.escalate ? "Take it to the owner's lead today." : "Still in time."}</p>)}
      {text && <><details><summary>Notice to {c.owner}</summary><pre>{text}</pre></details><p><Copy text={text} label="Copy notice" /></p></>}
    </div>
  );
}
