import { together, type Knot } from "./knots";
import type { Endpoint } from "./log";

export default function TableMap({ endpoints, follows, groups, chosen, choose }: { endpoints: Endpoint[]; follows: Set<string>; groups: Knot[]; chosen: string[]; choose: (id: string) => void }) {
  const written = endpoints.filter((e) => e.txs.length);
  const owned = groups.flatMap((g) => g.tables);
  const others = [...new Set(written.flatMap((e) => e.txs.flatMap((t) => t.writes.map((w) => w.table))))].filter((t) => !owned.includes(t));
  const tables = [...owned, ...others];
  const groupOf = (t: string) => groups.findIndex((g) => g.tables.includes(t));
  const rows = [...written].sort((a, b) => firstGroup(a) - firstGroup(b));
  function firstGroup(e: Endpoint) { const i = groups.findIndex((g) => g.endpoints.includes(e.id)); return i < 0 ? 99 : i; }
  return (
    <>
      <div className="scroll">
        <table className="map">
          <thead><tr><th>Move</th><th>Endpoint</th><th className="runs">Runs</th>{tables.map((t) => <th key={t} className={`t g${groupOf(t) % 8}`}><span>{t}</span></th>)}</tr></thead>
          <tbody>
            {rows.map((e) => {
              const now = new Set<string>(), later = new Set<string>();
              for (const tx of e.txs) { const k = together(e, tx, follows); tx.writes.forEach((w) => (k.includes(w) ? now : later).add(w.table)); }
              return (
                <tr key={e.id} className={chosen.includes(e.id) ? "sel" : ""}>
                  <td><label className="pick"><input type="checkbox" checked={chosen.includes(e.id)} aria-label={`Move ${e.id} first`} onChange={() => choose(e.id)} /></label></td>
                  <th scope="row">{e.id}</th>
                  <td className="runs">{e.calls}</td>
                  {tables.map((t) => {
                    const kind = now.has(t) ? "now" : later.has(t) ? "later" : e.reads.some((r) => r.table === t) ? "read" : "";
                    return <td key={t} className={`c g${groupOf(t) % 8}`}>{kind && <i className={kind} title={kind === "now" ? `changes ${t}` : kind === "later" ? `changes ${t}, may arrive later` : `reads ${t}`}><b>{kind === "now" ? "changes" : kind === "later" ? "later" : "reads"}</b></i>}</td>;
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="small swipe">Swipe the table sideways to see all {tables.length} tables.</p>
      <ul className="legend"><li><i className="now g0" /> changes it in the transaction</li><li><i className="later" /> may arrive later</li><li><i className="read" /> only reads it</li><li>Tick a box to change the move on the table.</li></ul>
    </>
  );
}
