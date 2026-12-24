import { useState } from "react";
import { readWithModel } from "./Ask";
import type { Evaluation, Item, Row } from "./types";
import { useWords, words } from "./words";

type Props = { item: Item; ev: Evaluation; row: Row; model: boolean; change: (f: (i: Item) => Item, on?: string) => void };

export function Talk({ item, ev, row, model, change }: Props) {
  const { w, b } = useWords();
  const [busy, setBusy] = useState(false);
  const cited = new Set([row.approved?.msg, row.factory?.msg, row.check?.msg]);
  const unread = item.messages.filter((m) => !m.tr && !m.trBy).slice(-12);

  async function all() {
    setBusy(true);
    for (const m of unread) if (!await readWithModel(item.sku, m.id, m.text, change)) break;
    setBusy(false);
  }
  return (
    <section className="box talkbox">
      <h3>{w("talk")}</h3>
      {model && unread.length > 0 && <button disabled={busy} onClick={all}>{w(busy ? "reading" : "model_all")}</button>}
      <ol className="talk">
        {item.messages.map((m) => (
          <li key={m.id} className={`from-${m.side} ${cited.has(m.id) ? "cited" : ""}`}>
            <div className="meta"><b>{w(m.side === "factory" ? "fac" : m.side)}</b> {m.who && ![words.fac, words.client, words.us].some((x) => x.some((y) => y === m.who)) && `${m.who} `}{m.date}</div>
            <p className="said">{m.text}</p>
            {m.tr && <p className="tr">{m.tr}</p>}
            <p className="note">{m.trBy === "wait" ? w("reading") : m.trBy === "refused" ? w("tr_refused") : m.trBy === "failed" ? w("tr_failed")
              : m.trBy ? w("tr_model", { m: m.trBy }) : !m.tr && !model ? w("no_tr") : ""}</p>
          </li>
        ))}
      </ol>
      {ev.refused_readings.length > 0 && (
        <details><summary>{w("refused_readings")} ({ev.refused_readings.length})</summary>
          <ul>{ev.refused_readings.map((r, n) => <li key={n}>{r.field}: {b(r.why)}</li>)}</ul>
        </details>
      )}
    </section>
  );
}
