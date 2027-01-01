import type { Desk } from "./types";
import { Badge } from "./Panels";
import { day } from "./view";

const full = (iso: string) => `${day(iso).slice(4)} ${iso.slice(0, 4)}`;

export function Approved({ desk }: { desk: Desk }) {
  const today = desk.now.slice(0, 10);
  return (
    <>
      <p className="summary"><b>What may be said, where, and since when.</b> The checks on the other screens use this table. {desk.product} and its texts are invented.</p>
      <section className="block">
        <div className="scroll">
          <table className="map">
            <thead><tr><th>Approved response</th>{Object.values(desk.countries).map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>
              {desk.documents.map((doc) => (
                <tr key={doc.label}>
                  <td><details><summary><b>{doc.label}</b> {doc.title}</summary><ol>{doc.sentences.map((s) => <li key={s}>{s}</li>)}</ol></details></td>
                  {Object.keys(desk.countries).map((m) => {
                    const span = doc.in_force[m];
                    const live = span && span[0] <= today && (!span[1] || today <= span[1]);
                    return <td key={m}>{!span ? <Badge tone="none">Not approved</Badge> : live ? <><Badge tone="ok">In force</Badge><br /><span className="small">since {full(span[0])}</span></>
                      : <><Badge tone="warn">Ended</Badge><br /><span className="small">{full(span[1]!)}</span></>}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
