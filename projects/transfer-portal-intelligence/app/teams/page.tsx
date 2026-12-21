import Link from "next/link";
import { teamIndex } from "@/lib/teams";
import { view } from "@/lib/view";

export default async function Page() {
  const { vid, day } = await view();
  const rows = await teamIndex(vid, day);
  return (
    <>
      <h1>Team pages</h1>
      <p className="lead">Every program with its portal departures, arrivals and open roster needs. Needs are computed from the roster: a position&apos;s target depth minus the players who are still on the team and have eligibility left.</p>
      <div className="card scroll">
        <table>
          <thead><tr><th>Team</th><th>Conference</th><th>Left for the portal</th><th>Arrived</th><th>Net</th><th>Open slots</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}><td><Link href={`/teams/${r.id}`}>{r.name}</Link></td><td>{r.conf}</td><td>{r.departures}</td><td>{r.arrivals}</td><td>{r.net > 0 ? `+${r.net}` : r.net}</td><td>{r.open_slots}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
