import { useState } from "react";
import type { Evaluation, Item, Row, Seen } from "./types";
import { around, decide } from "./view";
import { type Key, useWords, words } from "./words";

type Props = { item: Item; ev: Evaluation; row: Row; change: (f: (i: Item) => Item) => void };

export function Evidence({ item, ev, row, change }: Props) {
  const { w, b } = useWords();
  const seen = row.field === "version" ? (row.approved ? [row.approved] : []) : [...(row.history ?? []), ...(row.check ? [row.check] : [])];
  const key = [row.approved?.id, row.factory?.id, row.check?.id];
  const deciding = seen.filter((s) => !s.id || key.includes(s.id));
  const earlier = seen.filter((s) => s.id && !key.includes(s.id));
  return (
    <section className="box evidence" id="evidence">
      <h3>{w("evidence")} {b(row.label)}</h3>
      <p className={row.blocks ? "why hot" : "why"}>{b(row.reason)}</p>

      {row.choice && row.approved && row.factory?.value !== null && row.factory && (
        <fieldset className="route"><legend>{w("route")}</legend>
          {(["factory", "client"] as const).map((to) => (
            <button key={to} aria-pressed={row.ask === to} onClick={() => change((i) => decide(i, { kind: "route", field: row.field, to }))}>
              {to === "factory" ? w("hold_f", { v: b(row.approved!.text) }) : w("ask_c", { v: b(row.factory!.text) })}
            </button>
          ))}
        </fieldset>
      )}
      {row.status === "over" && row.factory && typeof row.factory.value === "number" && (
        <button className="main" onClick={() => change((i) => decide(i, { kind: "accept", field: row.field, value: row.factory!.value as number }))}>
          {w("accept", { v: b(row.factory.text) })}
        </button>
      )}
      {row.check?.id && (
        <div className="row">
          <button className="main" onClick={() => change((i) => decide(i, { kind: "confirm", claim: row.check!.id! }))}>{w("check_yes")}</button>
          <button onClick={() => change((i) => decide(i, { kind: "set_aside", claim: row.check!.id!, reason: `${words.misread[1]} ${words.misread[0]}` }))}>{w("check_no")}</button>
        </div>
      )}

      <ol className="quotes">
        {deciding.map((s) => <Quote key={s.id ?? s.msg} s={s} item={item} row={row} change={change} />)}
      </ol>
      {earlier.length > 0 && (
        <details><summary>{w("other_quotes")} ({earlier.length})</summary>
          <ol className="quotes">{earlier.map((s) => <Quote key={s.id} s={s} item={item} row={row} change={change} />)}</ol>
        </details>
      )}

      {ev.to_read.map((x) => (
        <div className="unread" key={x.msg}>
          <b>{w("to_read")}</b> {b(x.side)} {x.date}
          <p>“{item.messages.find((m) => m.id === x.msg)?.text}”</p>
          <p>{w("about")}: {[...x.topics.map(b), ...x.numbers, ...(x.words.length ? [`${w("unknown")}: ${x.words.map((s) => `“${s}”`).join(", ")}`] : [])].join(", ")}</p>
          <button onClick={() => change((i) => decide(i, { kind: "read", msg: x.msg }))}>{w("read_it")}</button>
        </div>
      ))}
    </section>
  );
}

function Quote({ s, item, row, change }: { s: Seen; item: Item; row: Row; change: Props["change"] }) {
  const { w, b } = useWords();
  const [why, setWhy] = useState<string | null>(null);
  const m = item.messages.find((x) => x.id === s.msg);
  const [before, value, after] = around(m?.text ?? s.quote, s);
  const counts = s.id && s.id === row.factory?.id ? w("counts_f") : s.id && s.id === row.approved?.id ? w("counts_a") : "";
  return (
    <li className={`from-${s.side}`}>
      <div className="meta"><b>{w(s.side === "factory" ? "fac" : s.side)}</b> {s.date} {counts && <span className="counts">{counts}</span>}</div>
      <p className="said">{before}{value && <mark>{value}</mark>}{after}</p>
      {m?.tr && <p className="tr">{m.tr}</p>}
      {s.id && (
        <div className="meta">
          {b(s.text)}{s.sum && ` (${s.sum})`}, {w(`st_${s.stance}` as Key)}, {w(s.source === "model" ? "by_model" : "by_rules")}
          {why === null ? <button className="link" onClick={() => setWhy("")}>{w("wrong")}</button> : (
            <form className="row" onSubmit={(e) => {
              e.preventDefault();
              if (why.trim().length >= 3) change((i) => decide(i, { kind: "set_aside", claim: s.id!, reason: why.trim() }));
            }}>
              <input autoFocus aria-label={w("why_wrong")} placeholder={w("why_wrong")} maxLength={300} value={why} onChange={(e) => setWhy(e.target.value)} />
              <button disabled={why.trim().length < 3}>{w("set_aside")}</button>
              <button type="button" className="link" onClick={() => setWhy(null)}>{w("cancel")}</button>
            </form>
          )}
        </div>
      )}
    </li>
  );
}
