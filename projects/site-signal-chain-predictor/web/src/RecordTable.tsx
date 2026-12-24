import type { Signal } from "./types";

const STATUS = {
  counted: "Counted",
  echo: "Repeat",
  expired: "Too old",
  out_of_order: "Wrong order",
  retracted: "Undone",
  elsewhere: "Other address",
  cancels: "Cancellation",
};

export function RecordTable({ records, kinds }: { records: Signal[]; kinds?: Record<string, string> }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>No.</th><th>Date</th>{kinds && <th>Does it count?</th>}<th>Address as written</th><th>What it says</th><th>Source</th>
          </tr>
        </thead>
        <tbody>
          {records.map((r) => (
            <tr key={r.id} className={`${r.status ?? ""} ${r.new ? "new" : ""}`}>
              <td>{r.id}{r.new && <span className="tag">new</span>}</td>
              <td className="nowrap">{r.date}</td>
              {kinds && (
                <td className="counts">
                  <b>{STATUS[r.status!]}{r.status === "counted" && r.points! > 0 && `, weight ${r.points}`}</b>
                  {r.reason && <small>{r.reason}</small>}
                </td>
              )}
              <td>{r.place}</td>
              <td className="says">
                {r.detail}
                {r.agent && <small>{r.agent}, used by {r.agent_companies?.toLocaleString("en-US")} companies</small>}
                {kinds && r.kind && <small>Read as: {kinds[r.kind]}{r.kind === "life_event" && " (internal only)"}</small>}
                {r.note_reading && (
                  <small>
                    Free text read by: <b>{r.note_reading.source}</b>
                    {r.note_reading.quote && <> from “{r.note_reading.quote}”</>}
                    {r.note_reading.why_not_model && <>. {r.note_reading.why_not_model}.</>}
                  </small>
                )}
              </td>
              <td>{r.source}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
