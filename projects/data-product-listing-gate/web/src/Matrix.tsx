import { Fragment, useState } from "react";
import type { Product } from "./api";
import { short } from "./view";

/** Long snake_case names may wrap after an underscore on a narrow screen. */
const wrap = (name: string) => name.split(/(?<=_)/).map((part, i) => <Fragment key={i}>{part}<wbr /></Fragment>);

export default function Matrix({ product }: { product: Product }) {
  const [picked, setPicked] = useState<{ who: string; table: string; column: string } | null>(null);
  const cells = product.rows.flatMap((r) => r.cells.map((c) => ({ who: r.who, ...c })));
  const worst = cells.find((c) => c.state === "open") ?? cells.find((c) => c.state === "blocked") ?? cells[0];
  const shown = cells.find((c) => c.who === picked?.who && c.table === picked.table && c.column === picked.column) ?? worst;
  if (!shown) return <section><h2>Who reads what</h2><p>Nobody can open this product, and nobody asked to.</p></section>;

  return (
    <section>
      <h2>Who reads what</h2>
      <p className="hint">Press a cell to see why.</p>
      <div className="split">
        <div className="scroll">
          <table className="matrix">
            <thead>
              <tr>
                <th scope="col">Group or person</th>
                {product.columns.map((c) => (
                  <th scope="col" key={c.table + c.column}>
                    {c.column === "*" ? <>{wrap(short(c.table))}<small>opens the table</small></>
                      : <>{wrap(c.column)}<small>{c.categories.join(" and ")}{c.waiting && ", not decided"}</small></>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {product.rows.map((r) => (
                <tr key={r.who}>
                  <th scope="row">{wrap(r.who)}{!r.group && <small>person or service</small>}</th>
                  {r.cells.map((c) => (
                    <td key={c.table + c.column}>
                      <button
                        className={`cell ${c.state}`}
                        aria-pressed={shown.who === r.who && shown.table === c.table && shown.column === c.column}
                        onClick={() => setPicked({ who: r.who, table: c.table, column: c.column })}
                      >
                        {c.text}
                      </button>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <aside aria-live="polite">
          <h3>{shown.who} and {short(shown.table)}{shown.column !== "*" && `.${shown.column}`}</h3>
          <p className={`state ${shown.state}`}>{shown.text}</p>
          <h4>What the catalog approved</h4>
          <p>{shown.paper}</p>
          <h4>What Unity Catalog does</h4>
          <ol>{shown.why.map((w) => <li key={w}>{w}</li>)}</ol>
        </aside>
      </div>
    </section>
  );
}
