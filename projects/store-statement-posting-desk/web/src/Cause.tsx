import { money, plural, type CauseDetail, type Fix } from "./api";

function FixCard({ fix, onApply, busy }: { fix: Fix; onApply?: () => void; busy: boolean }) {
  return (
    <section className={`fix ${fix.accepted ? "good" : "bad"}`}>
      <div className="fix-head">
        <h4>{fix.title}</h4>
        <span className={`tag ${fix.accepted ? "ok" : "no"}`}>{fix.accepted ? "Safe to apply" : "Refused"}</span>
      </div>
      <p>{fix.detail}</p>
      <ul className="checks">
        <li className={fix.validationPasses ? "yes" : "not"}>Validation: {fix.validationPasses ? "passes" : "still fails"}</li>
        <li className={fix.moneyAndStock === "agree" ? "yes" : "not"}>Money and stock: {fix.moneyAndStock}</li>
      </ul>
      {fix.reasons.length > 0 && (
        <ul className="reasons">
          {fix.reasons.map((r) => <li key={r}>{r}</li>)}
          {fix.moreReasons > 0 && <li>And {fix.moreReasons} more.</li>}
        </ul>
      )}
      {fix.controls.length > 0 && (
        <div className="scroll">
          <table>
            <thead><tr><th>Difference in</th><th className="num">Now</th><th className="num">After</th></tr></thead>
            <tbody>
              {fix.controls.map((c) => (
                <tr key={c.name + c.scope}>
                  <td>{c.name} <span className="dim">{c.scope}</span></td>
                  <td className="num">{c.money ? money(c.before, c.decimals, c.currency) : c.before}</td>
                  <td className={`num ${c.offAfter ? "off" : ""}`}>{c.money ? money(c.after, c.decimals, c.currency) : c.after}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {fix.accepted && <p className="frees">{fix.frees.length ? `Frees ${fix.frees.join(", ")} for posting.` : "The statement stays held by another cause."}</p>}
      {fix.accepted && onApply && <button className="primary" onClick={onApply} disabled={busy}>{fix.title}</button>}
    </section>
  );
}

export function Cause({ cause, onApply, busy }: { cause: CauseDetail; onApply?: (fix: string) => void; busy: boolean }) {
  const shown = cause.sales.slice(0, 8);
  const withMoney = shown.some((s) => s.total !== undefined);
  return (
    <article>
      <h2>{cause.title}</h2>
      <p>{cause.summary}</p>
      {cause.followUp && <p className="follow">{cause.followUp}</p>}
      <h3>What the evidence says</h3>
      <ul className="evidence">
        {cause.evidence.map((e) => <li key={e.text} className={e.fits ? "yes" : "not"}><b>{e.fits ? "Fits" : e.fits === false ? "Ruled out" : "Open"}</b><span>{e.text}</span></li>)}
      </ul>
      {cause.fixes.length > 0 && <>
        <h3>Each fix, tried on a copy of the day</h3>
        <div className="fixes">
          {cause.fixes.map((f) => <FixCard key={f.id} fix={f} busy={busy} onApply={onApply && (() => onApply(f.id))} />)}
        </div>
      </>}
      <h3>{withMoney ? plural(cause.sales.length, "failed sale") : "What failed"}</h3>
      <div className="scroll">
        <table>
          <thead><tr>{withMoney && <th>Receipt</th>}<th>Problem</th>{withMoney && <><th>Time</th><th className="num">Lines</th><th className="num">Total</th><th className="num">Paid</th></>}</tr></thead>
          <tbody>
            {shown.map((s, i) => (
              <tr key={i}>
                {withMoney && <td className="nowrap">{s.receipt ?? "-"}</td>}
                <td className="problem">{s.problem}</td>
                {withMoney && <>
                  <td>{s.time ?? "-"}</td>
                  <td className="num">{s.lines === undefined ? "-" : money(s.lines, s.decimals)}</td>
                  <td className="num">{s.total === undefined ? "-" : money(s.total, s.decimals)}</td>
                  <td className="num">{s.paid === undefined ? "-" : money(s.paid, s.decimals)}</td>
                </>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {cause.sales.length > shown.length && <p className="dim">And {cause.sales.length - shown.length} more.</p>}
    </article>
  );
}
