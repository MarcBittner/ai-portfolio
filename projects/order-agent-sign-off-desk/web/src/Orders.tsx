import { useEffect, useRef, useState } from "react";
import { post } from "./api";
import { OrderView } from "./OrderView";
import type { Case, Checked, Reading, Replay } from "./types";
import { num, usd } from "./view";

type Props = {
  r: Replay; thing: string; readings: Record<string, Reading>; keep: (id: string, reading: Reading) => void; change: (text: string, id: string) => void;
};
const STEP = 25;

export function Orders({ r, thing, readings, keep, change }: Props) {
  const views: [string, (c: Case) => boolean][] = [
    [r.own ? "Finished wrongly" : "Booked wrongly", (c) => c.wrong && !c.stopped_by.length], ["Handed to a person", (c) => c.stopped_by.length > 0],
    [r.own ? "Finished alone" : "Booked alone", (c) => !c.stopped_by.length]];
  const [view, setView] = useState(r.counts.wrong ? 0 : 1);
  const [many, setMany] = useState(STEP);
  const [chosen, setChosen] = useState<Checked | null>(null);
  const [error, setError] = useState("");
  const [reading, setReading] = useState("");
  const stop = useRef(false);
  const panel = useRef<HTMLDivElement>(null);
  const asked = useRef(0);
  useEffect(() => () => { stop.current = true; }, []);

  const body = (id: string, model: boolean) => ({ order_id: id, line: r.line, reading: model ? null : readings[id] ?? null, use_model: model });
  const look = async (id: string, model = false) => {
    const mine = ++asked.current;
    setError("");
    if (model) setReading(`Reading ${id} ...`);
    try {
      const c = await post<Checked>("/api/check", body(id, model));
      if (mine !== asked.current) return;
      setChosen(c);
      if (c.reading && model) keep(id, c.reading);
      if (!model) requestAnimationFrame(() => panel.current?.scrollIntoView({ block: "start", behavior: "smooth" }));
    } catch (e) {
      if (mine === asked.current) setError((e as Error).message);
    } finally {
      if (model) setReading("");
    }
  };
  // the open order follows the checks
  const key = JSON.stringify(r.line);
  const openId = chosen?.order_id ?? null;
  useEffect(() => {
    if (!openId) return;
    let live = true;
    post<Checked>("/api/check", body(openId, false)).then((c) => live && setChosen((old) => (old?.order_id === openId ? { ...c, source: old.source, sent: old.sent, trouble: old.trouble, refused: old.refused } : old))).catch(() => {});
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const letters = r.cases.filter((c) => c.unread && !c.by_model);
  const readAll = async () => {
    stop.current = false;
    setError("");
    for (const [i, c] of letters.entries()) {
      if (stop.current) break;
      setReading(`Reading order ${i + 1} of ${letters.length} ...`);
      try {
        const got = await post<Checked>("/api/check", body(c.id, true));
        if (got.trouble) { setError(`${got.trouble}. ${i} read, the rest stays as it was.`); break; }
        if (got.reading) keep(c.id, got.reading);
      } catch (e) { setError((e as Error).message); break; }
    }
    setReading("");
  };

  const list = r.cases.filter(views[view][1]);
  const counts = [r.counts.wrong, r.counts.stopped, r.counts.alone];
  return (
    <section>
      <h2>{r.own ? "Cases" : "Orders"} from {r.where}</h2>
      <div className="row" role="group" aria-label="Show">
        {views.map(([label], i) => <button key={label} className="quiet" aria-pressed={i === view} onClick={() => { setView(i); setMany(STEP); }}>{label} ({num(counts[i])})</button>)}
      </div>
      {r.model && !r.own && letters.length > 0 && !reading && (
        <p><button onClick={readAll}>Let the model read the {letters.length === 1 ? "order" : `${letters.length} orders`} the rules could not</button></p>)}
      {reading && <p role="status">{reading} <button className="quiet" onClick={() => { stop.current = true; }}>Stop</button></p>}
      {error && <p className="error" role="alert">{error}</p>}
      <div ref={panel} className="panel">
        {chosen && (
          <article>
            <div className="top"><h2>{chosen.order_id}</h2><button className="quiet" onClick={() => setChosen(null)}>Close</button></div>
            <OrderView c={chosen} />
            <div className="row">
              <button onClick={() => change(chosen.text, chosen.order_id!)}>Change this order</button>
              {r.model && <button className="quiet" disabled={!!reading} onClick={() => look(chosen.order_id!, true)}>Read it with the model</button>}
            </div>
          </article>
        )}
      </div>
      {!list.length ? <p>None. {view === 0 && `The agent got nothing wrong here with this line.`}</p> : (
        <div className="scroll">
          <table className="cards">
            <thead><tr><th>{r.own ? "Case" : "Order"}</th>{!r.own && <th>Customer</th>}<th className="n">Value</th><th className="n">Desk minutes</th><th>Handed over because this fails</th><th>{r.own ? "If finished alone" : "If booked alone"}</th></tr></thead>
            <tbody>
              {list.slice(0, many).map((c) => (
                <tr key={c.id} className={c.wrong && !c.stopped_by.length ? "bad" : ""}>
                  <td>{r.own ? c.id : <button className="link" onClick={() => look(c.id)}>{c.id}</button>}</td>
                  {!r.own && <td data-label="Customer">{c.customer}</td>}
                  <td className="n" data-label="Value">{usd(c.value)}</td><td className="n" data-label="Desk minutes">{num(c.minutes)}</td>
                  <td data-label="Fails">{c.stopped_by.join("; ") || "-"}</td><td data-label={r.own ? "If finished alone" : "If booked alone"}>{c.wrong ? `Wrong: ${c.note || "no note"}` : "Right"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.length > many && <p><button className="quiet" onClick={() => setMany(many + 100)}>Show more</button> {many} of {num(list.length)}</p>}
      {!r.own && <p className="hint">Values in euros and pounds are turned into dollars at 1.10 and 1.30.</p>}
      {r.hidden > 0 && <p className="hint">{num(r.hidden)} more {thing}s are counted but not listed.</p>}
    </section>
  );
}
