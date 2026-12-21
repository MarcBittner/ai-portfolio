import Link from "next/link";
import { notFound } from "next/navigation";
import { CLASSES, CONFERENCES, SCHOOLS, SPORTS, type Sport } from "@/lib/domain";
import { sb } from "@/lib/db";
import { ok } from "@/lib/queries";
import { rosterMatrix, teamFits, teamMoves, teamNeeds } from "@/lib/teams";
import { view } from "@/lib/view";
import { Act } from "@/components/Act";
import { AthleteRow, when } from "@/components/format";

export default async function Page({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ sport?: string }> }) {
  const { id } = await params;
  const sp = await searchParams;
  const school = SCHOOLS.find((s) => s.id === id);
  if (!school) notFound();
  const sport = (SPORTS.find((s) => s === sp.sport) ?? "Football") as Sport;
  const { vid, day } = await view();
  const [matrix, needs, moves, fol] = await Promise.all([
    rosterMatrix(vid, day, id, sport), teamNeeds(vid, day, id), teamMoves(vid, day, id),
    sb().then((c) => c.from("follows").select("ref").eq("visitor", vid).eq("kind", "team").eq("ref", id)).then(ok),
  ]);
  const fits = await teamFits(vid, day, id, sport, needs);
  const conf = CONFERENCES.find((c) => c.id === school.conf)!.name;
  const open = needs.filter((n) => n.sport === sport && n.open > 0);
  return (
    <>
      <p className="muted"><Link href="/teams">← All teams</Link></p>
      <h1>{school.name}</h1>
      <p className="lead">{conf} · {moves.departures.length} left for the portal · {moves.arrivals.length} arrived · day {day}</p>
      <div className="row"><Act url="/api/follow" body={{ kind: "team", ref: id, on: fol.length === 0 }} label={fol.length ? "Following in the feed" : "Follow in the feed"} className="sec" /></div>
      <div className="tabs">{SPORTS.map((s) => <Link key={s} href={`/teams/${id}?sport=${s}`} className={s === sport ? "on" : ""}>{s}</Link>)}</div>
      <div className="card scroll">
        <h3>Roster by position and class (players on the roster today)</h3>
        <table>
          <thead><tr><th>Position</th>{CLASSES.map((c) => <th key={c}>{c}</th>)}<th>Total</th><th>Target depth</th></tr></thead>
          <tbody>{matrix.map((m) => <tr key={m.position}><td>{m.position}</td>{CLASSES.map((c) => <td key={c}>{m.counts[c]}</td>)}<td>{m.total}</td><td>{m.target}</td></tr>)}</tbody>
        </table>
      </div>
      <div className="card">
        <h3>Open needs for {sport.toLowerCase()}</h3>
        <p className="muted">Need = target depth minus players still here with eligibility left (simplified rule). Arrivals count as soon as their destination is linked.</p>
        {open.length ? <div className="chips">{open.map((n) => <span className="chip" key={n.position}>{n.position}: {n.open} open ({n.returning} of {n.target})</span>)}</div> : <p>No open needs in {sport.toLowerCase()}.</p>}
      </div>
      <div className="card">
        <h3>Portal athletes who fit those needs</h3>
        {fits.length ? fits.map((f) => (
          <div key={f.athlete.id}>
            <AthleteRow a={f.athlete} />
            <div className="muted" style={{ paddingBottom: 8 }}>Why: {f.reason}</div>
          </div>
        )) : <p>No uncommitted portal athletes match an open need on this day.</p>}
      </div>
      <div className="two">
        <div className="card"><h3>Departures ({moves.departures.length})</h3>
          {moves.departures.length ? moves.departures.map((a) => <div className="feedrow" key={a.id}><span className="d">{when(a.entry_day ?? 0)}</span><span><Link href={`/athletes/${a.id}`}>{a.first} {a.last}</Link> <span className="muted">{a.sport} {a.position}, {a.cls} · {a.status === "committed" ? `to ${a.cur_name}` : "still in portal"}</span></span></div>) : <p className="muted">None yet.</p>}
        </div>
        <div className="card"><h3>Arrivals ({moves.arrivals.length})</h3>
          {moves.arrivals.length ? moves.arrivals.map((a) => <div className="feedrow" key={a.id}><span className="d">{when(a.commit_day ?? 0)}</span><span><Link href={`/athletes/${a.id}`}>{a.first} {a.last}</Link> <span className="muted">{a.sport} {a.position}, {a.cls} · from {a.origin_name ?? a.juco_school}</span></span></div>) : <p className="muted">None yet.</p>}
        </div>
      </div>
    </>
  );
}
