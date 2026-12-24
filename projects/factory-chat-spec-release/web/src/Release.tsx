import { useState } from "react";
import { api, ApiError, told } from "./api";
import { CopyButton } from "./CopyButton";
import type { Both, Evaluation, Item, Sheet } from "./types";
import { useWords } from "./words";

type Props = { item: Item; ev: Evaluation; tab: string; stale: boolean; change: (f: (i: Item) => Item, on?: string) => void };

export function Release({ item, ev, tab, stale, change }: Props) {
  const { w, b } = useWords();
  const [fault, setFault] = useState("none");
  const [busy, setBusy] = useState(false);
  const [trouble, setTrouble] = useState<{ code: string; text: Both | null } | null>(null);
  const clear = ev.blockers.length === 0;
  const due = clear && ev.state !== "released";

  async function go() {
    setBusy(true);
    setTrouble(null);
    try {
      const r = await api.release(tab, item, fault);
      change((i) => ({ ...i, erp: r.erp, released: r.released, sheet: r.sheet, pending: false, past: [] }), item.sku);
    } catch (e) {
      const status = e instanceof ApiError ? e.status : 0;
      if (status === 424 || status === 0) change((i) => ({ ...i, pending: true }), item.sku);
      else change((i) => ({ ...i, pending: false }), item.sku);
      setTrouble({ code: e instanceof ApiError ? e.code : "", text: told(e) });
    }
    setFault("none");
    setBusy(false);
  }

  async function load() {
    setBusy(true);
    try {
      const erp = await api.readErp(tab, item);
      change((i) => ({ ...i, erp, pending: false }), item.sku);
      setTrouble(null);
    } catch (e) {
      setTrouble({ code: "", text: told(e) });
    }
    setBusy(false);
  }

  return (
    <section className="box release" id="release">
      <h3>{w("changes")} <small>{item.sku}, {w("version")} {item.erp.version}</small></h3>
      {ev.changes.length === 0 ? <p className="note">{clear && w("no_changes")}</p> : (
        <>
          {!clear && <p className="note">{w("later")}</p>}
          <div className="scroll">
            <table>
              <thead><tr><th>{w("code")}</th><th>{w("now")}</th><th>{w("becomes")}</th><th>{w("because")}</th></tr></thead>
              <tbody>{ev.changes.map((c) => (
                <tr key={c.code}>
                  <td><code>{c.code}</code></td><td>{b(c.from_text) || w("none")}</td><td><b>{b(c.to_text)}</b></td>
                  <td><q>{c.quote}</q>{c.impact && <small className="hot">{b(c.impact)}</small>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </>
      )}
      {(trouble || item.pending) && due && (
        <p className="error" role="alert">{trouble?.code === "conflict" ? w("e409") : item.pending ? w("e424") : b(trouble?.text)}</p>
      )}
      {due && (
        <div className="row">
          {trouble?.code === "conflict"
            ? <button className="main" disabled={busy} onClick={load}>{w("load")}</button>
            : <button className="main" disabled={busy || stale} onClick={go}>{w(item.pending ? "finish" : item.released ? "again" : "go")}</button>}
          <label className="fault">{w("fault")}{" "}
            <select value={fault} onChange={(e) => setFault(e.target.value)}>
              <option value="none">{w("f_none")}</option><option value="lost_reply">{w("f_lost")}</option><option value="colleague">{w("f_colleague")}</option>
            </select>
          </label>
        </div>
      )}
      {item.erp.log && item.erp.log.length > 0 && (
        <details open><summary>{w("log")}</summary><ul className="log">{item.erp.log.map((l, n) => <li key={n}>{l}</li>)}</ul></details>
      )}
      {item.sheet && <OrderSheet sheet={item.sheet} old={ev.state !== "released"} />}
    </section>
  );
}

function OrderSheet({ sheet, old }: { sheet: Sheet; old: boolean }) {
  const { w } = useWords();
  const text = [
    `大货生产单 Bulk order sheet ${sheet.sku}, rev ${sheet.revision}, ERP v${sheet.erp_version}`,
    `${sheet.name.zh} ${sheet.name.en}: ${sheet.quantity.zh} ${sheet.quantity.en}`,
    ...sheet.lines.map((l) => `${l.label.zh} ${l.label.en}: ${l.text.zh} | ${l.text.en}`),
    ...sheet.notes.map((n) => `${n.zh} ${n.en}`),
  ].join("\n");
  return (
    <div className={`sheet ${old ? "old" : ""}`}>
      <h3>大货生产单 Bulk order sheet <small>{sheet.sku}, {w("revision")} {sheet.revision}, ERP {w("version")} {sheet.erp_version}</small></h3>
      {old && <p className="hot"><b>{w("sheet_old")}</b></p>}
      <p>{sheet.name.zh} {sheet.name.en}, <b>{sheet.quantity.zh} {sheet.quantity.en}</b></p>
      <div className="scroll">
        <table><tbody>{sheet.lines.map((l) => (
          <tr key={l.code}><th scope="row">{l.label.zh}<small>{l.label.en}</small></th><td>{l.text.zh}<small>{l.text.en}</small></td>
            <td><q>{l.quote}</q> <small>{l.date}{l.accepted && `, ${w("accepted")}`}</small></td></tr>
        ))}</tbody></table>
      </div>
      {sheet.notes.map((n, i) => <p key={i} className="note">{n.zh} {n.en}</p>)}
      <CopyButton text={text} />
    </div>
  );
}
