import type { Gate, Result } from "./types";
import { bridgeBars, money, signed, signedMoney, track } from "./view";

const STATUS = { pass: "Pass", unsure: "Not sure", fail: "Fail" };

export function Bridge({ result }: { result: Result }) {
  const bars = bridgeBars(result.bridge);
  const first = result.bridge[0].amount, last = result.bridge[result.bridge.length - 1];
  const looser = last.label.includes("now paid");
  return (
    <section>
      <h2>{looser
        ? <>Of the {money(first)} it stops, about {money(last.amount)} belongs to real users</>
        : <>It stops {money(first)}. Of that, {money(last.amount)} is fraud loss avoided.</>}</h2>
      <p className="muted">{result.evidence.rows.toLocaleString("en-US")} cash-outs over {result.evidence.span} days. {result.evidence.open.toLocaleString("en-US")} of them are too new to judge.</p>
      <ol className="bridge">
        {bars.map((b) => (
          <li key={b.key} className={`step ${b.key}`}>
            <span className="name">{b.label}</span>
            <span className="lane"><i style={{ left: `${b.from * 100}%`, width: `${Math.max((b.to - b.from) * 100, 0.4)}%` }} /></span>
            <span className="num">{money(b.amount)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

function reading(g: Gate) {
  if (g.key === "money") return { value: `${money(g.value)} a week`, limit: "above $0" };
  if (g.key === "loss") return { value: signedMoney(g.value), limit: `at most ${signedMoney(g.limit)}` };
  if (g.key === "people") return { value: signed(g.value, 1), limit: `at most ${signed(g.limit, 1)}` };
  return { value: g.value.toFixed(1), limit: `at least ${g.limit}` };
}

const edge = (g: Gate, x: number) => (g.key === "people" ? signed(x, 1) : money(x));

export function Gates({ gates }: { gates: Gate[] }) {
  return (
    <section>
      <h2>Four checks before it may ship</h2>
      <div className="scroll">
        <table className="gates stack">
          <thead><tr><th>Check</th><th>Result</th><th>Likely range</th><th>Needed</th><th></th></tr></thead>
          <tbody>
            {gates.map((g) => {
              const t = track(g), r = reading(g);
              const range = g.low === null || g.high === null ? null : `${edge(g, g.low)} to ${edge(g, g.high)}`;
              return (
                <tr key={g.key}>
                  <th scope="row">{g.label}</th>
                  <td className="num" data-label="Result">{r.value}</td>
                  <td data-label="Likely range">{range
                    ? <div className="range" title={`90% range ${range}, limit ${r.limit}`}>
                      <div className="track">
                        <i className="span" style={{ left: `${t.low * 100}%`, width: `${Math.max((t.high - t.low) * 100, 1)}%` }} />
                        <i className="dot" style={{ left: `${t.value * 100}%` }} />
                        <i className="limit" style={{ left: `${t.limit * 100}%` }} />
                      </div><small>{range}</small></div>
                    : <small className="muted">counted, not estimated</small>}</td>
                  <td className="nowrap" data-label="Needed">{r.limit}</td>
                  <td className="status"><span className={`tag ${g.status}`}>{STATUS[g.status]}</span></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="muted">Turned away means refused, or gave up at the ID check. Dot: the result. Bar: the 90% range when whole linked groups are redrawn at random. Upright line: the limit.</p>
    </section>
  );
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export function Groups({ result }: { result: Result }) {
  if (!result.groups.length) return null;
  return (
    <section>
      <h2>Who it catches, and who it hurts</h2>
      <p className="muted">Accounts that share a phone or a payout handle, directly or through others, count as one group. The three biggest on each side.</p>
      <div className="scroll">
        <table className="stack">
          <thead><tr><th>Group</th><th>Cash-outs it changes</th><th>Turned out to be</th><th>Main partner</th><th className="num">Saved or lost</th><th className="num">Share of the effect</th></tr></thead>
          <tbody>
            {result.groups.map((g, i) => (
              <tr key={i}>
                <td><b>{plural(g.accounts, "account")}, {plural(g.phones, "phone")}, {plural(g.payouts, "payout handle")}</b></td>
                <td data-label="Cash-outs">{g.cashouts}</td><td data-label="Turned out to be">{g.outcome === "real" ? "real users" : g.outcome}</td><td data-label="Main partner">{g.partner}</td>
                <td className="num" data-label="Saved or lost">{money(g.effect)}</td><td className="num" data-label="Share">{Math.round(g.share * 100)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
