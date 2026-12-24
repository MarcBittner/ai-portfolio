import { money, plural, usd, type Statement } from "./api";

const words = { held: "Held", stopped: "Stopped half way", ready: "Ready to post", posted: "Posted" };

interface Props { data: Statement; fault: string; setFault: (f: string) => void; onPost: () => void; openCause: (id: string) => void; busy: boolean }

export function StatementPanel({ data, fault, setFault, onPost, openCause, busy }: Props) {
  const m = (v: number) => money(v, data.decimals, data.currency);
  const n = (v: number) => money(v, data.decimals);
  const canPost = data.state === "ready" || data.state === "stopped";
  return (
    <article>
      <h2>Statement {data.statement}, {data.name} <span className={`tag ${data.state}`}>{words[data.state]}</span></h2>
      <p>{plural(data.sales, "sale")}, {m(data.value)}.{data.currency !== "USD" && ` That is ${usd(data.value * data.usdRate)} at the sample rate of ${data.usdRate}.`}{data.leftOut.length > 0 && ` ${plural(data.leftOut.length, "copy", "copies")} left out: ${data.leftOut.map((l) => l.id).join(", ")}.`}</p>
      {data.causes.length > 0 && <>
        <h3>Held by</h3>
        <ul className="links">{data.causes.map((c) => <li key={c.id}><button className="link" onClick={() => openCause(c.id)}>{c.title}</button></li>)}</ul>
      </>}
      {canPost && (
        <div className="post">
          <label>Head office link
            <select value={fault} onChange={(e) => setFault(e.target.value)}>
              <option value="none">Works</option>
              <option value="reply-lost">Drops after the invoice is posted</option>
              <option value="down">Down</option>
            </select>
          </label>
          <button className="primary" onClick={onPost} disabled={busy}>{data.state === "stopped" ? "Resume posting" : "Post statement"}</button>
        </div>
      )}
      <h3>Posting steps</h3>
      <ol className="steps">
        {data.steps.map((s) => (
          <li key={s.step} className={s.state}>
            <span>{s.name}</span>
            <span className="dim">{s.state === "waiting" ? "Waiting" : [s.voucher && `Voucher ${s.voucher}`, s.note].filter(Boolean).join(". ") || "Done"}</span>
          </li>
        ))}
      </ol>
      {data.vouchers.length > 0 && <>
        <h3>What head office holds for this statement, in {data.currency}</h3>
        <div className="scroll">
          <table>
            <thead><tr><th>Voucher</th><th>Account</th><th className="num">Debit</th><th className="num">Credit</th></tr></thead>
            <tbody>
              {data.vouchers.flatMap((v) => v.entries.map((e, i) => (
                <tr key={v.number + i} className={i === 0 ? "first" : ""}>
                  <td className="nowrap">{i === 0 ? v.number : ""}</td><td>{e.account}</td>
                  <td className="num">{e.debit ? money(e.debit, data.decimals) : ""}</td><td className="num">{e.credit ? money(e.credit, data.decimals) : ""}</td>
                </tr>
              )))}
            </tbody>
          </table>
        </div>
        <p>{plural(data.vouchers.filter((v) => v.step === "invoice").length, "invoice voucher")}. Store receivable left open: {m(data.receivableLeft)}.</p>
      </>}
      <h3>Uploaded sales against independent sources, money in {data.currency}</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Source</th><th>Result</th><th className="num">At source</th><th className="num">In statement</th></tr></thead>
          <tbody>
            {data.controls.map((c) => (
              <tr key={c.name}>
                <td>{c.name}</td>
                <td className={c.off ? "off" : ""}>{c.off ? `${c.off} of ${c.rows} off` : c.expected === c.actual ? "Agrees" : "Within limit"}</td>
                <td className="num">{c.money ? n(c.expected) : c.expected}</td><td className="num">{c.money ? n(c.actual) : c.actual}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </article>
  );
}
