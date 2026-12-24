import type { Evaluation, Row } from "./types";
import { type Key, useWords } from "./words";

export function Match({ ev, open, onOpen }: { ev: Evaluation; open: string; onOpen: (field: string) => void }) {
  const { w, b, other } = useWords();
  const result = (r: Row, where = "") => (
    <span className={where}><span className={`chip ${r.blocks ? "hold" : "ok"}`}>{w(`s_${r.status}` as Key)}</span>{r.accepted && <small>{w("accepted")}</small>}</span>
  );
  return (
    <div className="box scroll matchbox">
      <table className="match">
        <thead><tr><th>{w("field")}</th><th>{w("approved")}</th><th>{w("factory")}</th><th>{w("erp")}</th><th className="wide">{w("result")}</th></tr></thead>
        <tbody>
          {ev.rows.map((r) => {
            const change = ev.changes.find((c) => c.field === r.field);
            return (
              <tr key={r.field} className={`${r.blocks ? "blocks" : ""} ${r.field === open ? "open" : ""}`} onClick={() => onOpen(r.field)}>
                <th scope="row"><button className="link" aria-pressed={r.field === open}>{b(r.label)}</button><small>{r.label[other]}</small>{result(r, "narrow")}</th>
                <td>{r.owner === "buyer" ? <small>{b(r.limit) || w("limit_col")}</small> : r.approved ? b(r.approved.text) : <small>{w("none")}</small>}</td>
                <td className={r.blocks ? "hot" : ""}>{r.field === "version" ? "" : r.factory
                  ? r.factory.value !== null && r.factory.stance !== "refused" ? b(r.factory.text) : <q>{r.factory.quote}</q>
                  : <small>{w("none")}</small>}</td>
                <td>{change ? <><s>{b(r.erp) || w("none")}</s> → <b>{b(change.to_text)}</b></> : b(r.erp) || <small>{w("none")}</small>}</td>
                <td className="wide">{result(r)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
