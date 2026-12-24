import { type Changed, type CrewRow, type Move, count, short, usd } from "./api";
import { Strip } from "./Board";

type Props = { move: Move; crew: CrewRow; days: string[]; n: number; busy: boolean; conflict: Changed[] | null; onApprove: () => void; onReread: () => void };

function effect(m: Move) {
  const parts = [];
  if (m.idleSaved) parts.push(m.idleSaved > 0 ? `${count(m.idleSaved, "idle day")} saved` : `${count(-m.idleSaved, "idle day")} more`);
  if (m.lateSaved) parts.push(m.lateSaved > 0 ? `${count(m.lateSaved, "late day")} avoided` : `${count(-m.lateSaved, "late day")} more`);
  if (m.extraMiles) parts.push(`${count(Math.abs(m.extraMiles), "haul mile")} ${m.extraMiles > 0 ? "more" : "less"}`);
  return parts.join(", ");
}

export function MoveCard({ move: m, crew, days, n, busy, conflict, onApprove, onReread }: Props) {
  return (
    <li className="move">
      <div className="ticket">
        <span className="n">{n}</span>
        <div>
          <h3>{m.crew} to {m.name}{m.state ? `, ${m.state}` : ""}</h3>
          <p className="when">{m.haul ? <>{m.today ? "Load out today" : `Load out ${short(m.haul)}`}, crush from {short(m.start)}</> : <>Same site, crush from {short(m.start)}</>}</p>
        </div>
        <div className="worth"><strong>{usd(m.value)}</strong><small>{effect(m)}</small></div>
      </div>
      <Strip crew={crew} days={days} move={m} />
      {crew.why.map((w) => <p key={w}>{w}</p>)}
      {m.reasons.map((r) => <p key={r}>{r}</p>)}
      {conflict ? (
        <div className="stop" role="alert">
          <p><strong>Nothing was written.</strong> The calendar changed after you read it:</p>
          <ul>{conflict.map((c) => <li key={c.event}><b>{c.event}</b> {c.what}</li>)}</ul>
          <button onClick={onReread} disabled={busy}>Read the calendar again</button>
        </div>
      ) : <button className="go" onClick={onApprove} disabled={busy}>{m.donor ? "Approve and tell both crews" : "Approve and tell the crew"}</button>}
      <details>
        <summary>Calendar changes and message</summary>
        <div className="scroll"><table>
          <thead><tr><th>Booking</th><th>Now</th><th>After</th></tr></thead>
          <tbody>{m.changes.map((c) => <tr key={c.event}>
            <td>{c.event}<br /><small>{c.to.job}</small></td>
            <td>{c.from ? <>{c.from.crew}<br />{short(c.from.start)} to {short(c.from.end)}</> : "not booked"}</td>
            <td>{c.to.crew}<br />{short(c.to.start)} to {short(c.to.end)}</td></tr>)}</tbody>
        </table></div>
        {m.notes.map((note) => <p key={note.key}><b>To the {note.to} channel:</b> {note.text}</p>)}
      </details>
      {m.others.length > 0 && <details>
        <summary>Why not another job?</summary>
        <ul>{m.others.map((o) => <li key={o.job}><b>{o.name}:</b> {o.why}</li>)}</ul>
      </details>}
    </li>
  );
}
