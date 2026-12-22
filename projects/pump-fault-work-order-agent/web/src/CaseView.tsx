import { useState } from "react";
import { call, type Case, type Order, type Trend } from "./api";
import { chartPoints } from "./view";

function Chart({ t }: { t: Trend }) {
  const { y, line } = chartPoints(t.values, [t.high, t.low], 240, 64);
  const limit = t.high ?? t.low;
  return (
    <figure className={t.direction === "steady" ? "" : "moved"}>
      <figcaption><strong>{t.tag}</strong> {t.name}<span>{t.before} → {t.now} {t.unit}</span></figcaption>
      <svg viewBox="0 0 240 64" role="img" aria-label={`${t.tag} over seven days`}>
        {limit !== null && <line className="limit" x1="0" x2="240" y1={y(limit)} y2={y(limit)} />}
        <polyline points={line} />
      </svg>
      <small>{t.past_limit ? "Past alarm limit" : t.direction === "steady" ? "Steady" : "Changing"}
        {limit !== null && ` · limit ${limit} ${t.unit}`}</small>
    </figure>
  );
}

function WorkOrder({ order, onOrder }: { order: Order; onOrder: (o: Order) => void }) {
  const [title, setTitle] = useState(order.title);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const send = (path: string, body: unknown) =>
    call<Order>(`/api/orders/${order.id}/${path}`, body).then((o) => { setError(""); onOrder(o); })
      .catch((e) => setError(e.message));
  return (
    <section className="card order">
      <h3>Draft work order <span className="pill">{order.priority}</span> <span className="pill">{order.status}</span></h3>
      <label>Title
        <input value={title} disabled={order.status !== "draft"} onChange={(e) => setTitle(e.target.value)} />
      </label>
      <ol>{order.steps.map((s) => <li key={s}>{s}</li>)}</ol>
      {order.permits.length > 0 && <p><strong>Permits:</strong> {order.permits.join(", ")}</p>}
      {order.parts.length > 0 && <p><strong>Parts:</strong> {order.parts.join(", ")}</p>}
      <p><strong>Based on:</strong> {order.cites.join(", ")}</p>
      {order.status === "draft" && (
        <div className="row">
          <button onClick={() => send("review", { decision: "approved", title })}>Approve work order</button>
          <input placeholder="Why is it wrong?" value={reason} onChange={(e) => setReason(e.target.value)} />
          <button className="quiet" onClick={() => send("review", { decision: "rejected", reason })}>Reject</button>
        </div>
      )}
      {order.status === "approved" && (
        <div className="row">
          <span>After the job:</span>
          <button onClick={() => send("outcome", { found: true })}>Technician confirmed the fault</button>
          <button className="quiet" onClick={() => send("outcome", { found: false })}>Fault not found</button>
        </div>
      )}
      {order.status === "rejected" && <p>Rejected: {order.reason}. It is listed under Field feedback.</p>}
      {order.status === "closed" && (
        <p>{order.found ? "Fault confirmed. The avoided downtime now counts in Plant summary."
          : "Fault not found. No value is counted, and it is listed under Field feedback."}</p>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}

export function CaseView({ data, onOrder }: { data: Case; onOrder: (o: Order) => void }) {
  return (
    <section className="case">
      <div className={"card verdict" + (data.cause ? "" : " unsure")}>
        <h2>{data.asset}: {data.cause ? data.causes[0].name : "Cause not clear yet"}</h2>
        <p>{data.handover.text}</p>
        <small>Handover note written by: {data.handover.source}. {data.handover.checked}.</small>
      </div>
      <div className="charts">{data.trends.map((t) => <Chart key={t.tag} t={t} />)}</div>
      <div className="two">
        <section className="card">
          <h3>Possible causes</h3>
          {data.causes.map((c) => (
            <details key={c.key} open={c.key === data.cause}>
              <summary><meter min={0} max={1} value={c.score} /> {Math.round(c.score * 100)}% {c.name}</summary>
              <ul>
                {c.fits.map((f) => <li key={f} className="for">{f}</li>)}
                {c.against.map((f) => <li key={f} className="against">{f}</li>)}
                {c.not_measured.length > 0 && <li>No sensor for: {c.not_measured.join(", ")}</li>}
              </ul>
            </details>
          ))}
          <h3>Connected equipment</h3>
          <ul>{data.graph.map((g) => (
            <li key={g.from + g.to}>{g.from} <em>{g.relation.replace("_", " ")}</em> {g.to} <small>({g.tag}: {g.name})</small></li>
          ))}</ul>
          <h3>Records used</h3>
          {data.documents.map((d) => (
            <details key={d.id}><summary><strong>{d.id}</strong> {d.title}</summary>
              <p><small>{d.kind}, {d.date}</small><br />{d.text}</p></details>
          ))}
        </section>
        <WorkOrder order={data.work_order} onOrder={onOrder} />
      </div>
      <details className="card">
        <summary>What each agent did ({data.trace.length} steps)</summary>
        <ol>{data.trace.map((s) => <li key={s.agent}><strong>{s.agent}</strong> <code>{s.tool}</code><br />{s.result}</li>)}</ol>
      </details>
    </section>
  );
}
