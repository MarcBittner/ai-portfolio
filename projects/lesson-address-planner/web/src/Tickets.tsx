import { useEffect, useState } from "react";
import type { Reply, Setup, Ticket } from "./api";
import { number, TICKETS } from "./words";

/** Keeps what is typed until the field is left, so that half a number starts nothing. */
function Days({ value, label, onSet }: { value: number; label: string; onSet: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const commit = () => {
    const v = Math.round(Number(text));
    if (text.trim() === "" || !(v >= 0 && v <= 365)) setText(String(value));
    else if (v !== value) onSet(v);
  };
  return <input type="number" min={0} max={365} aria-label={label} value={text} onChange={(e) => setText(e.target.value)}
    onBlur={commit} onKeyDown={(e) => e.key === "Enter" && commit()} />;
}

export function Tickets({ reply, setup, change, busy }: { reply: Reply; setup: Setup; change: (part: Partial<Setup>) => void; busy: boolean }) {
  const { steps, missed, cheapest } = reply.order;
  const left = steps.some((s) => !setup.shipped.includes(s.ticket));
  const where = setup.csv ? "on your crawl" : "on the sample site";
  const ship = (list: Ticket[]) => change({ shipped: list, broken: false });
  if (!steps.length) return <section id="tickets"><h2>Tickets</h2><p>Nothing to do: each address already says what it should.</p></section>;
  return (
    <section id="tickets">
      <h2>{reply.searches ? "Tickets, in the order that costs the fewest searches" : "Tickets"}</h2>
      <p>{!reply.searches ? <>Add a <code>searches</code> column to the crawl to get the best order. Without it, the order says nothing about risk.</>
        : missed < cheapest
        ? <>In this order, {number(missed)} searches meet a lesson that is hard to find while the work goes on. With the shortest ticket first it would be {number(cheapest)}. Both follow from the days below, one ticket at a time, 30 days to a month.</>
        : missed ? <>In this order, {number(missed)} searches meet a lesson that is hard to find while the work goes on. Shortest ticket first does no worse here.</>
        : <>No searches are at risk on the way.</>}</p>
      <div className="scroll"><table className="tickets">
        <thead><tr><th>Ticket</th><th>Addresses</th><th>Days</th><th>At risk after it, in this order</th><th>At risk if it shipped first</th><th /></tr></thead>
        <tbody>{steps.map((s, i) => {
          const done = setup.shipped.includes(s.ticket), worse = s.first > reply.today.answers;
          return <tr key={s.ticket} className={done ? "done" : ""}>
            <th>{done ? "✓" : `${i + 1}.`} {TICKETS[s.ticket].name}<div className="quiet">{TICKETS[s.ticket].what}</div></th>
            <td data-label="Addresses">{number(s.pages)}</td>
            <td data-label="Days"><Days value={s.days} label={`Days for ${TICKETS[s.ticket].name}`} onSet={(v) => change({ days: { ...setup.days, [s.ticket]: v } })} /></td>
            <td data-label="At risk after it, in this order">{number(s.after.answers)}</td>
            <td data-label="At risk if it shipped first" className={worse ? "off" : ""}>{number(s.first)}{worse && <div>{" "}worse than today</div>}</td>
            <td>{!done && <button className="plain" disabled={busy || setup.broken} aria-label={`Ship now: ${TICKETS[s.ticket].name}`} onClick={(e) => { if (e.detail < 2) ship([...setup.shipped, s.ticket]); }}>Ship now</button>}</td>
          </tr>;
        })}</tbody>
      </table></div>
      {reply.searches > 0 && <p className={`now ${reply.now.answers > reply.today.answers ? "off" : ""}`} aria-live="polite"><b>{number(reply.now.answers)} searches a month at risk now</b>{setup.shipped.length > 0 && `, ${number(reply.today.answers)} before the first ticket`}.</p>}
      <div className="buttons">
        {left && <button className="plain" disabled={busy || setup.broken} onClick={() => ship(steps.map((s) => s.ticket))}>Ship all</button>}
        {setup.shipped.length > 0 && !setup.broken && <button className="plain" disabled={busy} onClick={() => ship([])}>Undo all</button>}
      </div>
      {setup.shipped.length > 0 && <Check reply={reply} setup={setup} where={where} busy={busy} change={change} />}
    </section>
  );
}

function Check({ reply, setup, where, busy, change }: { reply: Reply; setup: Setup; where: string; busy: boolean; change: (part: Partial<Setup>) => void }) {
  const what = setup.csv ? "The change was made on a copy of your crawl." : "The sample site was served again and crawled again.";
  return reply.differ ? (
    <div className="check stopped" id="check" role="alert">
      <h3>Release stopped: {reply.differ} {reply.differ === 1 ? "address differs" : "addresses differ"} from the plan</h3>
      <p>{what} {setup.broken && "A template dropped the language from the canonical, so translations point to the default language."}</p>
      {reply.differ > reply.stopped.length && <p>The first {reply.stopped.length}:</p>}
      <ul>{reply.stopped.map((s) => <li key={s}>{s}</li>)}</ul>
      <button className="main" disabled={busy} onClick={() => change({ broken: false })}>Roll back</button>
    </div>
  ) : (
    <div className="check" id="check">
      <h3>Release check passed {where}</h3>
      <p>{what} Each address carries what the shipped tickets promise.</p>
      {setup.shipped.includes("canonical") && <button className="plain" disabled={busy} onClick={() => change({ broken: true })}>Release a template bug</button>}
    </div>
  );
}
