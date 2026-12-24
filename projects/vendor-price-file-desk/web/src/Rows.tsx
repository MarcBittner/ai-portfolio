import { Fragment, useMemo, useState } from "react";
import { count, filterRows, FIXABLE, type Filter, isRepaired, trace, usd, WHY } from "./logic";
import type { Check, Row, State } from "./types";

const LABEL: Record<State, string> = {
  hold: "Held", stop: "Will stop", change: "Will change", missing: "Missing, kept", new: "Not carried", same: "No change",
};
const PAGE = 40;

export function Rows({ check, typed, onType }: { check: Check; typed: Record<string, string>; onType: (sku: string, cost: string | null) => void }) {
  const [filter, setFilter] = useState<Filter>("hold");
  const [text, setText] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [limit, setLimit] = useState(PAGE);
  const rows = useMemo(() => filterRows(check.rows, filter, text), [check, filter, text]);
  const s = check.summary;
  const chips: [Filter, string, number][] = [
    ["hold", "Held", s.held], ["change", "Will change", s.up + s.down + s.cost_only], ["stop", "Will stop", s.stop],
    ["missing", "Missing, kept", s.missing], ["repaired", "SKU repaired", check.rows.filter(isRepaired).length],
    ["new", "Not carried", s.new], ["same", "No change", s.same], ["all", "All", check.rows.length],
  ];
  return (
    <section className="card" aria-label="Rows">
      <h2>Row by row</h2>
      <p className="quiet">Press a row to see how its price comes about, or why it is held.</p>
      <div className="chips" role="group" aria-label="Show rows">
        {chips.filter(([f, , n]) => n > 0 || f === "hold" || f === "all").map(([f, label, n]) => (
          <button key={f} aria-pressed={filter === f} onClick={() => { setFilter(f); setLimit(PAGE); setOpen(null); }}>
            {label} <b>{n}</b>
          </button>
        ))}
      </div>
      <input type="search" aria-label="Find a SKU or a name" placeholder="Find a SKU or a name" value={text} maxLength={80} onChange={(e) => { setText(e.target.value); setLimit(PAGE); }} />
      {rows.length ? (
        <div className="scroll">
          <table className="rows">
            <thead>
              <tr><th>SKU</th><th>Item</th><th>What happens</th><th className="n">Cost of one</th><th className="n">Price</th><th className="n">Sold, 30 days</th></tr>
            </thead>
            <tbody>
              {rows.slice(0, limit).map((r) => {
                const id = `${r.line}/${r.sku}`;
                return (
                  <Fragment key={id}>
                    <tr className={`item ${r.state}`}>
                      <td className="sku">
                        <button className="link" aria-expanded={open === id} onClick={() => setOpen(open === id ? null : id)}>{r.sku}</button>
                        {isRepaired(r) && <small>in the file: {r.file_sku}</small>}
                      </td>
                      <td className="wide">{r.name}</td>
                      <td><span className={`tag ${r.state}`}>{LABEL[r.state]}</span>{r.state === "hold" && <small>{WHY[r.reason]}</small>}{r.typed && <small>cost typed by you</small>}</td>
                      <td className="n" data-label="Cost of one"><Move from={r.old_cost} to={r.cost} held={r.state === "hold"} /></td>
                      <td className="n" data-label="Price"><Move from={r.old_price} to={r.price} held={false} /></td>
                      <td className="n" data-label="Sold, 30 days">{r.collection ? r.units30 : ""}</td>
                    </tr>
                    {open === id && (
                      <tr className="detail"><td colSpan={6}><Detail key={`${id}${r.cost}`} row={r} typed={typed[r.sku]} onType={onType} /></td></tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="none">{text ? `Nothing here matches "${text}".` : filter === "hold" ? "No row is held." : "No rows here."}</p>
      )}
      {rows.length > limit && <button onClick={() => setLimit(limit + 200)}>Show more, {count(rows.length - limit, "row")} left</button>}
    </section>
  );
}

function Move({ from, to, held }: { from: string | null; to: string | null; held: boolean }) {
  if (to === null || from === null || Number(from) === Number(to)) return <>{usd(from ?? to)}</>;
  return <><span className="old">{usd(from)}</span> <b className={held ? "bad" : ""}>{usd(to)}</b></>;
}

function Detail({ row, typed, onType }: { row: Row; typed: string | undefined; onType: (sku: string, cost: string | null) => void }) {
  const [cost, setCost] = useState(typed ?? "");
  const value = Number(cost.replace(/[$,\s]/g, ""));
  const good = cost.trim() !== "" && Number.isFinite(value) && value >= 0.01 && value < 1_000_000;
  return (
    <div className="inside">
      {row.note && <p><b>{row.state === "hold" ? "Held. " : ""}</b>{row.note}{row.line > 0 && row.state === "hold" ? ` Line ${row.line} of the file.` : ""}</p>}
      {row.steps && (
        <>
          <ol className="trace" aria-label="How the price comes about">
            {trace(row.steps, row.typed).map((s, i) => <li key={i}><span>{s.label}</span><b>{s.value}</b></li>)}
          </ol>
          <p className="quiet">
            {row.state === "hold" ? `This would be the price. Until the row is settled, the store keeps ${usd(row.old_price)}.` : `Margin at this price: ${row.steps.margin}%.`}
          </p>
        </>
      )}
      {row.state === "hold" && FIXABLE.has(row.reason) && (
        <form className="row" onSubmit={(e) => { e.preventDefault(); if (good) onType(row.sku, value.toFixed(2)); }}>
          <label>Right cost of one <input inputMode="decimal" value={cost} maxLength={12} onChange={(e) => setCost(e.target.value)} placeholder={row.old_cost ?? ""} /></label>
          <button className="primary" disabled={!good}>Use this cost</button>
          {cost.trim() !== "" && !good && <span className="bad">Type an amount, such as 142.50.</span>}
        </form>
      )}
      {typed !== undefined && <button onClick={() => onType(row.sku, null)}>Go back to the file's cost</button>}
    </div>
  );
}
