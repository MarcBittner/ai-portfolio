import { useEffect, useState } from "react";
import { call, type Customers as Data, type Source } from "./api";
import { matches } from "./format";

type Props = { load: number; role: string; decisions: Record<string, boolean>;
  setDecisions: (d: Record<string, boolean>) => void };

const describe = (r: Source) =>
  `${r.source} ${r.source_id}: ${r.first_name ?? "web visitor"} ${r.last_name ?? ""}, ${r.email ?? "no email"}, ${r.phone ?? "no phone"}`;

export function Customers({ load, role, decisions, setDecisions }: Props) {
  const [data, setData] = useState<Data>();
  const [error, setError] = useState("");
  const [find, setFind] = useState("");
  const [open, setOpen] = useState<string>();

  useEffect(() => {
    let live = true;
    call<Data>("/api/customers", { load, role, decisions })
      .then((d) => live && (setData(d), setError("")))
      .catch((e: Error) => live && setError(e.message));
    return () => { live = false; };
  }, [load, role, decisions]);

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <p>Loading...</p>;
  const t = data.totals;
  const chosen = data.customers.find((c) => c.id === open);
  return (
    <>
      <div className="cards">
        <div><b>{t.records}</b>source records</div>
        <div><b>{t.customers}</b>known customers</div>
        <div><b>{t.emailable}</b>may be emailed</div>
        <div><b>{t.unknown}</b>unknown web visitors</div>
        <div className={t.waiting ? "warn" : ""}><b>{t.waiting}</b>matches to decide</div>
      </div>

      <h2>Needs a decision</h2>
      {data.review.map((r) => (
        <div className="review" key={r.pair}>
          <p><strong>{r.why}</strong></p>
          <p>{describe(r.a)}</p>
          <p>{describe(r.b)}</p>
          <div className="bar">
            <button className={r.decision === true ? "on" : ""}
              onClick={() => setDecisions({ ...decisions, [r.pair]: true })}>Same person</button>
            <button className={r.decision === false ? "on" : ""}
              onClick={() => setDecisions({ ...decisions, [r.pair]: false })}>Different people</button>
          </div>
        </div>
      ))}

      <h2>Customers</h2>
      <div className="bar">
        <label>Find<input value={find} onChange={(e) => setFind(e.target.value)} placeholder="name or email" /></label>
      </div>
      {chosen && (
        <div className="detail">
          <h3>{chosen.name}</h3>
          <div className="scroll"><table>
            <thead><tr><th>Source</th><th>Record</th><th>Email</th><th>Phone</th><th>Joined because</th></tr></thead>
            <tbody>{chosen.records.map((r) => (
              <tr key={r.source + r.source_id}>
                <td>{r.source}</td><td>{r.source_id}{r.hits ? ` (${r.hits} hits)` : ""}</td>
                <td>{r.email ?? ""}</td><td>{r.phone ?? ""}</td>
                <td>{r.rules.join("; ") || "only record"}</td>
              </tr>))}</tbody>
          </table></div>
        </div>
      )}
      <div className="scroll tall"><table>
        <thead><tr><th>Customer</th><th>Email</th><th>Sources</th><th>Loyalty</th><th>Web hits</th><th>Email allowed</th></tr></thead>
        <tbody>{data.customers.filter((c) => matches(find, c.name, c.email)).map((c) => (
          <tr key={c.id} className={c.id === open ? "picked" : ""}>
            <td><button className="link" onClick={() => setOpen(c.id)}>{c.name}</button></td>
            <td>{c.email ?? ""}</td><td>{c.sources.join(" + ")}</td><td>{c.tier ?? ""}</td><td>{c.hits}</td>
            <td>{c.email_ok ? "yes" : "no"}</td>
          </tr>))}</tbody>
      </table></div>
    </>
  );
}
