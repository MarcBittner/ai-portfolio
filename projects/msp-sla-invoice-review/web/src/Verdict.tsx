import type { Result } from "./types";
import { money, percent, scaleFrom } from "./view";

const days = (n: number) => (n === 0 ? "today" : `${n} day${n === 1 ? "" : "s"} left`);

export default function Verdict({ result, tiers }: { result: Result; tiers: { below: number; credit: number }[] }) {
  const d = result.decision;
  const measure = d.measure ?? "resolution";
  const said = result.reported_rates[measure];
  const what = measure === "resolution" ? "resolved in time" : "answered in time";
  const other = measure === "resolution" ? "response" : "resolution";
  return (
    <section className="verdict">
      <div>
        <h2>
          {d.rate === null ? "No ticket counts in this month." : said === null
            ? <>By the contract's clock, <strong>{d.rate}%</strong> of tickets were {what}.</>
            : <>The provider reports {said}% of tickets {what}. By the contract's clock it is <strong>{d.rate}%</strong>.</>}
        </h2>
        {d.rate !== null && <Scale rate={d.rate} said={said} tiers={tiers} />}
        <p className="muted">
          {result.ticket_count} tickets checked.{" "}
          {other === "response" ? "First response" : "Resolution"}: reported {percent(result.reported_rates[other])}, by the contract {percent(d.rates[other])}.
        </p>
        {d.to_next_tier && (
          <p>
            <b>{d.to_next_tier.tickets === 1 ? "One ticket" : `${d.to_next_tier.tickets} tickets`}</b> won back by the provider
            cuts the credit from {d.credit_percent}% to {d.to_next_tier.credit_percent}%.
            {d.exit_right && d.to_target > 0 && <> {d.to_target} would lift this month to {result.sla_target}%.</>}
          </p>
        )}
      </div>
      <dl>
        <div>
          <dt>Pay now</dt>
          <dd>{money(d.pay_now)}</dd>
          <p>of {money(result.invoice.invoiced)} invoiced</p>
        </div>
        <div>
          <dt>{d.claim_later ? "Claim on the next invoice" : "Hold back and dispute"}</dt>
          <dd>{money(d.held)}</dd>
          <p>
            {money(result.invoice.overbilled)} overbilled, {money(d.credit)} service credit.{" "}
            {d.held > 0 && (d.dispute_days_left < 0 ? <>The dispute period ended on {d.dispute_by_text}.</>
              : <>Dispute by {d.dispute_by_text} ({days(d.dispute_days_left)}).</>)}
          </p>
        </div>
        <div>
          <dt>Contract</dt>
          <dd className="words">{d.headline}</dd>
          <p>{d.exit_right
            ? `${d.misses.length} missed months, ${d.misses_needed} needed to leave without the ${money(d.exit_fee)} exit fee.`
            : `${d.misses.length} of the ${d.misses_needed} missed months needed to leave without the exit fee.`}{" "}
            {d.notice_days_left < 0 ? `The notice date was ${d.notice_by_text}.` : `Notice date: ${days(d.notice_days_left)}.`}</p>
        </div>
      </dl>
    </section>
  );
}

function Scale({ rate, said, tiers }: { rate: number; said: number | null; tiers: { below: number; credit: number }[] }) {
  const from = scaleFrom([rate, said ?? 100, ...tiers.map((t) => t.below)]);
  const x = (v: number) => (100 * (v - from)) / (100 - from);
  const edges = [...tiers].sort((a, b) => a.below - b.below);
  const bands = [...edges.map((t, i) => ({ a: i ? edges[i - 1].below : from, b: t.below, name: `${t.credit}% credit` })),
    { a: edges.at(-1)?.below ?? from, b: 100, name: "No credit" }];
  return (
    <div className="scale" role="img"
      aria-label={`Scale from ${from} to 100 percent. Provider ${said ?? "none"}, contract ${rate}. ${edges.map((t) => `Below ${t.below}: ${t.credit}% credit`).join(". ")}`}>
      {said !== null && <div className="mark said" style={{ left: `${x(said)}%` }}><span>Reported {said}%</span></div>}
      <div className="bands">
        {bands.map((b) => <div key={b.name + b.a} style={{ width: `${x(b.b) - x(b.a)}%` }} title={`${b.a}% to ${b.b}%: ${b.name}`}><span>{b.name}</span></div>)}
      </div>
      <div className="mark ours" style={{ left: `${x(rate)}%` }}><span>Contract {rate}%</span></div>
      <div className="ticks">{edges.map((t) => <i key={t.below} style={{ left: `${x(t.below)}%` }}>{t.below}</i>)}</div>
    </div>
  );
}
