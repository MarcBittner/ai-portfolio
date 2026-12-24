"use client";

import { evidence, nameOf, oneLine, pagesInWords } from "../lib/explain";
import { expectedTotal, money, ownOrders } from "../lib/rules";
import type { Finding, Matter } from "../lib/search";
import type { Names, Settings } from "../lib/types";

const PAGES = 6;

export function FindingView({ finding, matters, settings, names }: {
  finding: Finding; matters: Matter[]; settings: Settings; names: Names;
}) {
  const { smallest: c, trace, violations, rule } = finding;
  const times = new Map<string, number>();
  for (const o of c.orders) times.set(o.placedAt, (times.get(o.placedAt) ?? 0) + 1);
  const rows = [...c.orders, ...(c.late ? [c.late] : [])].sort((a, b) => b.placedAt.localeCompare(a.placedAt) || b.id - a.id);
  const own = new Set(ownOrders(c).map((o) => o.id));
  const bad = new Set(violations.map((v) => v.orderId));
  const shown = evidence(finding);
  const showsInvoice = rule === "open" || rows.some((o) => o.invoice === null);
  const showsMoney = rule === "money" || rows.some((o) => o.discountBp > 0);

  const got = (id: number, index: number) => {
    const wrong = violations.find((v) => v.orderId === id && (rule === "money" || rule === "open"));
    if (wrong) {
      const order = c.orders.findIndex((o) => o.id === id);
      const node = wrong.page === null ? trace.byId[order]?.response.data?.order : trace.pages[wrong.page - 1]?.response.data?.orders.nodes.find((n) => n.id === id);
      if (!node) return "does not open";
      return rule === "money" ? `total ${money(node.totalCents)}` : node.invoiceNumber === null ? "no invoice" : `invoice ${node.invoiceNumber || "(blank)"}`;
    }
    const pages = trace.pages.flatMap((p, i) => (p.response.data?.orders.nodes.some((n) => n.id === id) ? [i + 1] : []));
    if (violations.some((v) => v.orderId === id && v.kind === "opened")) return "opens by its number";
    if (pages.length > 0) return `on page ${pages.slice(0, 4).join(" and ")}`;
    return index >= 0 && (own.has(id) || c.late?.id === id) ? "never" : "no";
  };

  return (
    <>
      <div className="scroll">
        <table className="case">
          <caption>Signed in: <b>{nameOf(names, c.viewer)}</b>. The list shows <b>{c.pageSize}</b> {c.pageSize === 1 ? "order" : "orders"} a page.</caption>
          <thead><tr><th>Order</th><th>Placed by</th>{rule !== "money" && <th>Placed at</th>}{showsMoney && <><th>Lines</th><th>Total, agreed</th></>}{showsInvoice && <th>Invoice</th>}{rule !== "money" && <th>Should show</th>}<th>Buyer sees it</th></tr></thead>
          <tbody>
            {rows.slice(0, 12).map((o, i) => (
              <tr key={o.id} className={bad.has(o.id) ? "bad" : undefined}>
                <td>{o.id}</td>
                <td>{nameOf(names, o.company)}</td>
                {rule !== "money" && <td className={(times.get(o.placedAt) ?? 0) > 1 ? "same" : undefined}>{o.placedAt}{o === c.late && ", after page 1"}</td>}
                {showsMoney && <><td>{o.lines.map((l) => `${l.quantity} × ${money(l.unitCents)}`).join(", ")}{o.discountBp > 0 && `, less ${o.discountBp / 100}%`}</td><td>{money(expectedTotal(o, settings.rounding))}</td></>}
                {showsInvoice && <td>{o.invoice ?? "none yet"}</td>}
                {rule !== "money" && <td>{o === c.late ? "may" : own.has(o.id) ? "yes, once" : "no"}</td>}
                <td><b>{got(o.id, i)}</b></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > 12 && <p className="quiet">{rows.length - 12} more orders are part of this case.</p>}

      <ol className="pages" aria-label="Pages the buyer got">
        {trace.pages.slice(0, PAGES).map((p, i) => {
          const nodes = p.response.data?.orders.nodes ?? [];
          return (
            <li key={i}>
              <span>Page {i + 1}</span>
              {p.response.errors ? <em>error</em> : nodes.length === 0 ? <em>empty</em>
                : nodes.slice(0, 5).map((n, k) => <b key={k} className={own.has(n.id) || c.late?.id === n.id ? undefined : "leak"}>{n.id}</b>)}
              {nodes.length > 5 && <span>+{nodes.length - 5}</span>}
            </li>
          );
        })}
        {trace.pages.length > PAGES && <li><span>and {trace.pages.length - PAGES} more</span></li>}
      </ol>

      <h3>Change one thing and run it again</h3>
      <ul className="matters">
        {matters.map((m) => <li key={m.change} className={m.passes ? "ok" : "no"}><span>{m.passes ? "Passes" : "Still fails"}</span><div>{m.change}</div></li>)}
      </ul>

      <h3>{shown.label}: the SQL that ran</h3>
      {shown.exchange.sql.slice(0, 4).map((s, i) => <pre key={i}>{s.line !== null && <i>line {s.line} </i>}{oneLine(s)}</pre>)}
      {shown.exchange.sql.length > 4 && <p className="quiet">and {shown.exchange.sql.length - 4} more statements.</p>}
      <details>
        <summary>GraphQL answer</summary>
        <p className="quiet">{pagesInWords(finding)}</p>
        <pre>{JSON.stringify({ variables: shown.exchange.variables, response: shown.exchange.response }, null, 2)}</pre>
      </details>
    </>
  );
}
