import { useMemo, useState } from "react";
import { type Board, type Data, list, money } from "./domain/advice";
import { showDay } from "./domain/dates";
import { CAUSES, type Code, type Decisions, type Unit } from "./domain/reconcile";
import { FIX_NAMES, type FixKind } from "./domain/rules";

const total = (b: Board, code: Code) => Object.values(b.stock.models).reduce((s, m) => s + (m.causes[code] ?? 0), 0);
const cap = (s: string) => s[0].toUpperCase() + s.slice(1);

export function StockProof({ board }: { board: Board }) {
  const rows = Object.entries(board.stock.models);
  const keep = (m: string) => board.input.models[m]?.reserve ?? 0;
  const line = (name: string, r: number, u: number, f: number, k: number, free: number) => (
    <><th scope="row">{name}</th><td className="num">{r}</td><td className="num bad">{r - u - f}</td><td className="num">{f}</td>
      <td className="num"><b>{u}</b></td><td className="num">{k}</td><td className="num">{free}</td></>
  );
  const t = rows.reduce((a, [m, c]) => [a[0] + c.reported, a[1] + c.usable, a[2] + c.fixing, a[3] + keep(m), a[4] + Math.max(0, c.usable - keep(m))], [0, 0, 0, 0, 0]);
  return (
    <div className="scroll">
      <table>
        <thead><tr><th scope="col">Model</th><th className="num">Warehouse says ready</th><th className="num">Cannot ship</th><th className="num">Being fixed</th><th className="num">Proven by serial</th><th className="num">Kept for swaps</th><th className="num">Free for waves</th></tr></thead>
        <tbody>{rows.map(([m, c]) => <tr key={m}>{line(m, c.reported, c.usable, c.fixing, keep(m), Math.max(0, c.usable - keep(m)))}</tr>)}</tbody>
        <tfoot><tr>{line("All", t[0], t[1], t[2], t[3], t[4])}</tr></tfoot>
      </table>
    </div>
  );
}

export function Fixes({ board, onFixes }: { board: Board; onFixes: (k: FixKind[]) => void }) {
  const ordered = board.fixes.filter((f) => f.ordered).map((f) => f.kind);
  return (
    <div className="scroll">
      <table>
        <thead><tr><th scope="col">Fix</th><th className="num">Terminals it frees</th><th className="num">Weeks</th><th className="num">Warehouse fee</th><th className="num">Delay cost it saves</th><th /></tr></thead>
        <tbody>
          {board.fixes.map((f) => (
            <tr key={f.kind} className={f.ordered ? "ordered" : ""}>
              <th scope="row">{cap(FIX_NAMES[f.kind])}</th>
              <td className="num">{f.units}</td><td className="num">{f.weeks}</td><td className="num">{money(f.fee)}</td><td className="num">{money(f.saves)}</td>
              <td>
                {f.ordered
                  ? <button onClick={() => onFixes(ordered.filter((k) => k !== f.kind))}>Cancel {FIX_NAMES[f.kind]}</button>
                  : <button disabled={!f.units} onClick={() => onFixes([...ordered, f.kind])}>Order {FIX_NAMES[f.kind]}</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const PAGE = 25;
type Filter = Code | "shelf" | "decided" | "all";

export function Serials({ board, data, decisions, filter, onFilter, decide }: {
  board: Board; data: Data; decisions: Decisions; filter: Filter; onFilter: (f: Filter) => void; decide: (p: Partial<Decisions>) => void;
}) {
  const [query, setQuery] = useState("");
  const [shown, setShown] = useState(PAGE);
  const units = board.stock.units;
  const decided = (u: Unit) => u.serial in decisions.counts || decisions.blocked.includes(u.serial);
  const codes = Object.keys(CAUSES) as Code[];
  const count = useMemo(() => {
    const n: Partial<Record<Code, number>> = {};
    for (const u of units) if (u.findings[0]) n[u.findings[0].code] = (n[u.findings[0].code] ?? 0) + 1;
    if (data.warehouse.unreadable.length) n.unreadable = data.warehouse.unreadable.length;
    return n;
  }, [units, data]);
  const clean = query.trim().toUpperCase().replace(/[\s-]/g, "");
  const hits = units.filter((u) => clean
    ? u.serial.includes(clean)
    : filter === "all" ? u.findings.length > 0 : filter === "decided" ? decided(u) : filter === "shelf" ? u.shelf && u.findings.length > 0 : u.findings[0]?.code === filter);
  const setCount = (serial: string, v?: "found" | "missing") => {
    const { [serial]: _, ...rest } = decisions.counts;
    decide({ counts: v ? { ...rest, [serial]: v } : rest });
  };
  const cause = filter in CAUSES ? CAUSES[filter as Code] : null;
  return (
    <>
      <div className="filters">
        <label className="field"><span>Show</span>
          <select value={filter} onChange={(e) => { onFilter(e.target.value as Filter); setQuery(""); setShown(PAGE); }}>
            <option value="shelf">All units that keep stock from shipping</option>
            <option value="all">All units with a finding</option>
            <option value="decided">Decided by you ({units.filter(decided).length})</option>
            <optgroup label="By finding">{codes.filter((c) => count[c] || c === filter).map((c) => <option key={c} value={c}>{CAUSES[c].name} ({count[c] ?? 0})</option>)}</optgroup>
          </select>
        </label>
        <label className="field"><span>Look up a serial</span>
          <input value={query} placeholder="any part of it" onChange={(e) => { setQuery(e.target.value); setShown(PAGE); }} />
        </label>
      </div>
      {cause && !clean && <p className="rule"><b>Rule.</b> {cause.rule} <b>Next.</b> {cause.action}. <b>Owner:</b> {cause.owner}.</p>}
      {filter === "unreadable" && !clean ? (
        <div className="scroll"><table><thead><tr><th>Line in the warehouse report</th><th>Serial as sent</th><th>Model</th></tr></thead>
          <tbody>{data.warehouse.unreadable.slice(0, 200).map((x) => <tr key={x.line}><td>{x.line}</td><td className="mono">{x.raw || "blank"}</td><td>{x.model}</td></tr>)}</tbody></table></div>
      ) : hits.length === 0 ? <p className="quiet">{clean ? `No serial contains "${query}".` : "Nothing here."}</p> : (
        <div className="scroll">
          <table className="serials">
            <thead><tr><th>Serial</th><th>Model</th><th>Warehouse</th><th>Our register</th><th>Last sale</th><th>Finding</th><th>Your decision</th></tr></thead>
            <tbody>{hits.slice(0, shown).map((u) => <SerialRow key={u.serial} u={u} decisions={decisions} setCount={setCount} decide={decide} />)}</tbody>
          </table>
        </div>
      )}
      {hits.length > shown && <button className="more" onClick={() => setShown(shown + 100)}>Show more, {hits.length - shown} left</button>}
    </>
  );
}

function SerialRow({ u, decisions, setCount, decide }: { u: Unit; decisions: Decisions; setCount: (s: string, v?: "found" | "missing") => void; decide: (p: Partial<Decisions>) => void }) {
  const top = u.findings[0];
  const counted = decisions.counts[u.serial];
  const blocked = decisions.blocked.includes(u.serial);
  const canCount = u.findings.some((f) => CAUSES[f.code].resolve === "count");
  const security = top && CAUSES[top.code].owner === "Security" && top.code !== "flagged-on-shelf";
  return (
    <tr>
      <td className="mono">{u.serial}{u.zerosLost && <small>zeros lost in one file</small>}</td>
      <td>{u.model}</td>
      <td>{u.warehouse.length ? u.warehouse.map((w, i) => <div key={i}>{w.status.toLowerCase()} {w.bin}{w.movedOn !== null && <small>{showDay(w.movedOn)}</small>}</div>) : "not listed"}</td>
      <td>{u.register ? <>{u.register.state === "UNCLEAR" ? `"${u.register.stateText}"` : u.register.state.toLowerCase()} {u.register.merchant}{u.register.since !== null && <small>{showDay(u.register.since)}</small>}</> : "not listed"}</td>
      <td>{u.sales[0] ? <>{showDay(u.sales[0].lastSale)}<small>{u.sales[0].merchant}</small></> : "none"}</td>
      <td className="finding">
        {top ? u.findings.map((f) => <div key={f.code}><b>{CAUSES[f.code].name}</b><small>{f.text}</small></div>) : u.shelf ? "Proven, can ship" : "Records agree"}
        {u.state === "fixing" && <small>being fixed, usable in week {u.fromWeek}</small>}
      </td>
      <td className="acts">
        {counted && <button onClick={() => setCount(u.serial)}>Undo the count</button>}
        {!counted && canCount && <>
          <button onClick={() => setCount(u.serial, "found")}>In the bin</button>
          <button onClick={() => setCount(u.serial, "missing")}>Not in the bin</button>
        </>}
        {security && (blocked
          ? <button onClick={() => decide({ blocked: decisions.blocked.filter((s) => s !== u.serial) })}>Undo the block</button>
          : <button onClick={() => decide({ blocked: [...decisions.blocked, u.serial] })}>Mark as blocked</button>)}
      </td>
    </tr>
  );
}

export function Causes({ board, onShow }: { board: Board; onShow: (c: Code) => void }) {
  const codes = (Object.keys(CAUSES) as Code[]).filter((c) => total(board, c));
  const models = Object.keys(board.stock.models);
  return (
    <div className="scroll">
      <table>
        <thead><tr><th scope="col">Why it cannot ship</th>{models.map((m) => <th key={m} className="num">{m}</th>)}<th>Who acts</th><th /></tr></thead>
        <tbody>{codes.map((c) => (
          <tr key={c}>
            <th scope="row">{CAUSES[c].name}</th>
            {models.map((m) => <td key={m} className="num">{board.stock.models[m].causes[c] ?? ""}</td>)}
            <td>{CAUSES[c].owner}</td>
            <td><button onClick={() => onShow(c)} aria-label={`Show serials: ${CAUSES[c].name}`}>Show serials</button></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

export function bestText(b: Board): { text: string; act: FixKind[] | null } {
  const ordered = b.fixes.filter((f) => f.ordered).map((f) => f.kind);
  const add = b.best.kinds.filter((k) => !ordered.includes(k));
  const names = (ks: FixKind[]) => list(ks.map((k) => FIX_NAMES[k]));
  const idle = b.fixes.filter((f) => !b.best.kinds.includes(f.kind) && f.units).map((f) => f.kind);
  if (add.length) {
    const now = b.plan.cost;
    return {
      act: b.best.kinds,
      text: `Order the ${names(add)}. The warehouse fee is ${money(b.best.fee)} in all and the cost of delay falls from ${money(now)} to ${money(b.best.cost)}.` +
        (idle.length ? ` Leave the ${names(idle)}: on top of that it would not pay for its fee.` : ""),
    };
  }
  const waste = b.fixes.filter((f) => f.ordered && f.saves < f.fee).map((f) => f.kind);
  if (waste.length) return { act: null, text: `The ${names(waste)} costs more than the delay it saves. You can cancel it.` };
  return { act: null, text: ordered.length ? "The fixes you ordered pay for themselves. No other fix would." : "No fix would save more than its fee. Nothing to order." };
}
export type { Filter };
