import type { Tour } from "../server/tours";
import { usePoll } from "./usePoll";

export function Tours() {
  const { data } = usePoll<{ tours: Tour[] }>("/api/tours");
  if (!data) return null;
  return (
    <div className="card">
      <h2>Booked tours</h2>
      {!data.tours.length ? (
        <p className="note">No tours yet. Book one under Find a home.</p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Tour</th>
                <th>Status</th>
                <th>When</th>
                <th>Home</th>
                <th>Agent</th>
                <th>Buyer</th>
                <th>Calendar tries</th>
              </tr>
            </thead>
            <tbody>
              {data.tours.map((t) => (
                <tr key={t.id}>
                  <td>{t.id}</td>
                  <td>
                    <span className={t.status === "confirmed" ? "tag" : "tag wait"}>{t.status}</span>
                  </td>
                  <td>
                    {t.day} {t.time}
                  </td>
                  <td>{t.street}</td>
                  <td>{t.agent}</td>
                  <td>{t.name}</td>
                  <td>{t.attempts}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
