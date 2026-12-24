import { useState } from "react";
import type { Shared } from "./App";
import { download, send } from "./api";
import type { Circuit, Group, Row, Unmatched as UnmatchedData, UnmatchedOrder } from "./types";
import { useLoad } from "./useLoad";
import { count, DECISION, many, money, status } from "./view";

const PAGE = 40;

function Waiting({ error }: { error: string }) {
  return error ? <p role="alert">{error}</p> : <p className="quiet">Loading…</p>;
}

function PoleLink({ id, go }: { id: string; go: Shared["go"] }) {
  return <button className="link" onClick={() => go(`pole/${id}`)}>{id}</button>;
}

function More({ shown, total, more }: { shown: number; total: number; more: () => void }) {
  if (shown >= total) return null;
  return <button className="second" onClick={more}>Show more ({count(total - shown)} left)</button>;
}

export function LedgerList({ name, title, go, version }: Shared & { name: string; title: string }) {
  const [rows, error] = useLoad<Row[]>(`/api/lists/${name}`, version);
  const [shown, setShown] = useState(PAGE);
  if (!rows) return <Waiting error={error} />;
  return (
    <>
      <h2>{title}</h2>
      <p>{many(rows.length, "pole")}, {money(rows.reduce((s, r) => s + r.cost, 0))} planned replacement cost. Highest cost first.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Pole</th><th>District</th><th className="n">Cost</th><th>Why it was planned</th><th>Decision</th><th className="n">Safety factor</th><th className="n">Limit</th><th>Order</th><th>What happened</th></tr></thead>
          <tbody>
            {rows.slice(0, shown).map((r) => (
              <tr key={r.pole_id}>
                <td><PoleLink id={r.pole_id} go={go} /></td><td>{r.district}</td><td className="n">{money(r.cost)}</td><td>{r.reason}</td>
                <td><span className={`mark ${r.decision}`}>{DECISION[r.decision]}</span></td>
                <td className="n">{r.high - r.low < 0.005 ? r.low.toFixed(2) : `${r.low.toFixed(2)} to ${r.high.toFixed(2)}`}{r.source !== "screening check" && <small> {r.source}</small>}</td>
                <td className="n">{r.at_least.toFixed(2)}</td>
                <td>{r.order_id ? <>{r.order_id} <small>{r.state}{r.order_type === "reinforce" ? ", reinforce" : ""}</small></> : "none"}</td><td>{status(r)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <More shown={shown} total={rows.length} more={() => setShown(shown + 100)} />
    </>
  );
}

function MatchForm({ order, act }: { order: UnmatchedOrder; act: Shared["act"] }) {
  const [pole, setPole] = useState("");
  const use = (id: string) => act(
    () => send<{ pole_id: string }>("/api/matches", { order_id: order.order_id, pole_id: id }),
    (r) => `Order ${order.order_id} now belongs to pole ${r.pole_id}.`);
  return (
    <form className="row" onSubmit={(e) => { e.preventDefault(); if (pole.trim()) use(pole); }}>
      {order.candidates.map((c) => <button type="button" className="second" key={c} onClick={() => use(c)}>Use {c}</button>)}
      <input aria-label={`Pole number for ${order.order_id}`} placeholder="Pole number" size={10} value={pole} onChange={(e) => setPole(e.target.value)} />
      <button disabled={!pole.trim()}>Match</button>
    </form>
  );
}

export function Unmatched({ act, version }: Shared) {
  const [data, error] = useLoad<UnmatchedData>("/api/unmatched", version);
  if (!data) return <Waiting error={error} />;
  return (
    <>
      <h2>Not matched</h2>
      <p>{many(data.orders.length, "work order")} without a pole. A doubtful pair is never joined for you. Until it is fixed, its pole counts as having no order.</p>
      <div className="scroll">
        <table className="stack">
          <thead><tr><th>Order</th><th>Number on it</th><th>State</th><th>Why it is not matched</th><th>Fix it by hand</th></tr></thead>
          <tbody>{data.orders.map((o) => (
            <tr key={o.order_id}><td data-label="Order">{o.order_id}</td><td data-label="Number on it">{o.pole_ref.trim() || "blank"}</td><td data-label="State">{o.state}</td><td className="wide">{o.reason}</td><td><MatchForm order={o} act={act} /></td></tr>
          ))}</tbody>
        </table>
      </div>
      {data.plan.length > 0 && <>
        <h3>In the plan, but not in the pole list</h3>
        <div className="scroll"><table>
          <thead><tr><th>Pole</th><th className="n">Row in the plan</th><th className="n">Cost</th><th>Why</th></tr></thead>
          <tbody>{data.plan.map((p) => <tr key={p.row}><td>{p.pole_id}</td><td className="n">{p.row}</td><td className="n">{money(p.cost)}</td><td className="wide">{p.reason}</td></tr>)}</tbody>
        </table></div>
      </>}
    </>
  );
}

export interface Recorded { pole_id: string; after: Row["decision"]; measured: boolean; low: number; high: number; at_least: number }

export function sayRecorded(r: Recorded): string {
  if (r.after === "measure") return `Pole ${r.pole_id}: recorded, but not settled yet. The card now shows the next measurement.`;
  const proof = r.after === "keep" && !r.measured ? " It is not counted as proven until circumference and shell are both measured." : "";
  return `Pole ${r.pole_id}: ${DECISION[r.after].toLowerCase()}. Safety factor ${r.low.toFixed(2)}, limit ${r.at_least.toFixed(2)}.${proof}`;
}

export function MeasureForm({ id, input, unit, act }: { id: string; input: string; unit: string; act: Shared["act"] }) {
  const [value, setValue] = useState("");
  const ready = value.trim() !== "" && Number.isFinite(Number(value));
  return (
    <form className="row" onSubmit={async (e) => {
      e.preventDefault();
      if (ready && await act(() => send<Recorded>(`/api/poles/${id}/measurements`, { input, value: Number(value) }), sayRecorded)) setValue("");
    }}>
      <input aria-label={`Measured value for pole ${id}, in ${unit}`} inputMode="decimal" size={6} value={value} onChange={(e) => setValue(e.target.value)} />
      <span>{unit}</span>
      <button disabled={!ready}>Record measurement</button>
    </form>
  );
}

export function MeasureList({ summary, act, go, version }: Shared) {
  const [rows, error] = useLoad<Row[]>("/api/lists/measure", version);
  const [shown, setShown] = useState(PAGE);
  if (!rows) return <Waiting error={error} />;
  const v = summary.visits;
  return (
    <>
      <h2>Measure first</h2>
      {v.visits > 0
        ? <p><b>{count(v.visits_for_80)}</b> of {many(v.visits, "visit")} cover 80 % of the {money(v.open_amount)} still open. The pole with the most money waiting comes first. Where one value may not be enough, the card names the next.</p>
        : <p>Nothing is left to measure.</p>}
      <div className="row"><button className="second" onClick={() => act(() => download("/api/crew-cards.csv", "crew-cards.csv"), () => "Downloaded crew-cards.csv.")}>Download the crew cards</button></div>
      <ol className="cards">
        {rows.slice(0, shown).map((r) => (
          <li key={r.pole_id}>
            <div>
              <p><b>Pole <PoleLink id={r.pole_id} go={go} />:</b> {r.visit!.text}</p>
              <p className="quiet small">{r.district}, circuit {r.circuit ?? "not given"}. {money(r.cost)} is waiting on it. Safety factor now between {r.low.toFixed(2)} and {r.high.toFixed(2)}, limit {r.at_least.toFixed(2)}.
                {r.visit!.also_record.length > 0 && <> While there, also record {r.visit!.also_record.join(" and ")}: money counts only when it is measured.</>}</p>
            </div>
            <MeasureForm id={r.pole_id} input={r.visit!.input} unit={r.visit!.unit} act={act} />
          </li>
        ))}
      </ol>
      <More shown={shown} total={rows.length} more={() => setShown(shown + 100)} />
    </>
  );
}

function Circuits({ version, go }: { version: number; go: Shared["go"] }) {
  const [data] = useLoad<Circuit[]>("/api/circuits", version);
  if (!data) return null;
  const x = (v: number) => 60 + v * 720, y = (v: number) => 14 + v * 290;
  return (
    <figure>
      <div className="scroll"><svg className="map-drawing" viewBox="0 0 800 320" role="img" aria-label="Circuits as lines, with a dot for each proven pole that still has an open order">
        {data.map((c) => (
          <g key={c.circuit}>
            <polyline points={c.points.map((p) => `${x(p[0])},${y(p[1])}`).join(" ")} className="wire" />
            {c.points.length > 0 && <text x={52} y={y(c.points[0][1]) + 4} textAnchor="end">{c.circuit}</text>}
            {c.open.map(([id, a, b]) => <circle key={id} cx={x(a)} cy={y(b)} r="4.5" onClick={() => go(`pole/${id}`)}><title>Pole {id}</title></circle>)}
          </g>
        ))}
      </svg></div>
      <figcaption className="quiet small">Circuits drawn from the coordinates in the pole list. Each dot is a proven pole with an open order.</figcaption>
    </figure>
  );
}

export function OpenOrders({ summary, act, go, version }: Shared) {
  const [groups, error] = useLoad<Group[]>("/api/open-groups", version);
  const [rows] = useLoad<Row[]>("/api/lists/still_open", version);
  const [shown, setShown] = useState(PAGE);
  if (!groups) return <Waiting error={error} />;
  const districts = [...new Set(groups.map((g) => g.district))];
  const stop = (district: string) => act(() => send<{ stopped: number }>("/api/orders/stop", { district }),
    (r) => `${many(r.stopped, "order")} in ${district} marked as stopped.`);
  return (
    <>
      <h2>Proven, but order still open</h2>
      {groups.length === 0 ? <p>No proven pole has an open replacement order.</p> : <>
        <p>{many(summary.still_open.poles, "pole")}, {money(summary.still_open.dollars)} of work that the check says is not needed. Oldest due date first.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>District</th><th>Planner</th><th className="n">Orders</th><th className="n">Planned cost</th><th className="n">Value of deferring</th><th>Oldest due</th></tr></thead>
            {districts.map((d) => {
              const inside = groups.filter((g) => g.district === d);
              return (
                <tbody key={d}>
                  {inside.map((g, i) => (
                    <tr key={g.planner}>
                      {i === 0 && <th rowSpan={inside.length} scope="rowgroup">{d}{summary.sample && <><br /><button onClick={() => stop(d)} aria-label={`Mark orders stopped in ${d}`}>Mark orders stopped</button></>}</th>}
                      <td>{g.planner}</td><td className="n">{g.poles}</td><td className="n">{money(g.dollars)}</td><td className="n">{money(g.value)}</td><td>{g.oldest_due ?? "no date"}</td>
                    </tr>
                  ))}
                </tbody>
              );
            })}
          </table>
        </div>
        {!summary.sample && <p className="quiet">Stop the orders in your own work order system. Then load a new export in the value review.</p>}
        <div className="row"><button className="second" onClick={() => act(() => download("/api/orders-to-stop.csv", "orders-to-stop.csv"), () => "Downloaded orders-to-stop.csv.")}>Download the orders to stop</button></div>
        <Circuits version={version} go={go} />
        {rows && <>
          <h3>The orders</h3>
          <div className="scroll"><table>
            <thead><tr><th>Order</th><th>Pole</th><th>District</th><th>Planner</th><th>Due</th><th>Result known since</th><th className="n">Planned cost</th></tr></thead>
            <tbody>{rows.slice(0, shown).map((r) => <tr key={r.order_id}><td>{r.order_id}</td><td><PoleLink id={r.pole_id} go={go} /></td><td>{r.district}</td><td>{r.planner}</td><td>{r.due_date ?? "no date"}</td><td>{r.result_date ?? "no date"}</td><td className="n">{money(r.cost)}</td></tr>)}</tbody>
          </table></div>
          <More shown={shown} total={rows.length} more={() => setShown(shown + 100)} />
        </>}
      </>}
    </>
  );
}
