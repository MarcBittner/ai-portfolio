import Link from "@/components/Link";
import { notFound } from "next/navigation";
import { CLASSES, CONFERENCES, SCHOOLS } from "@/lib/domain";
import type { AthleteCard } from "@/lib/queries";
import { rosterMatrix, teamFits, teamMoves, teamNeeds } from "@/lib/teams";
import { playerHref, sampleSport, type Ctx } from "@/lib/ui";
import { Badge, Card, Guess, Head, Pos } from "../kit/ui";
import { CLASS_WORD } from "./words";

export async function TeamSample({ id, c }: { id: string; c: Ctx }) {
  const school = SCHOOLS.find((s) => s.id === id);
  if (!school) notFound();
  const sport = sampleSport(c.sport);
  const [matrix, needs, moves] = await Promise.all([rosterMatrix(c.vid, c.day, id, sport), teamNeeds(c.vid, c.day, id), teamMoves(c.vid, c.day, id)]);
  const fits = await teamFits(c.vid, c.day, id, sport, needs);
  const open = needs.filter((n) => n.sport === sport && n.open > 0);
  const list = (title: string, all: AthleteCard[], out: boolean) => {
    const mine = all.filter((a) => a.sport === sport);
    return (
      <Card title={`${title} (${mine.length})`}>
        {mine.length ? <ul>{mine.map((a) => <li key={a.id} className="rowline py-2"><Link href={playerHref(a.id)} className="font-semibold">{a.first} {a.last}</Link> <span className="muted">{a.position}, {CLASS_WORD[a.cls] ?? a.cls}</span><div className="muted">{out ? (a.status === "committed" ? `To ${a.cur_name}` : "Still in the portal") : `From ${a.origin_name ?? a.juco_school ?? "a school not listed"}`}</div></li>)}</ul> : <p className="muted">None yet. Press Advance one day.</p>}
      </Card>
    );
  };
  return (
    <div className="stack">
      <p><Link href="/coach/teams">All teams</Link></p>
      <Head title={school.name} lead={`${CONFERENCES.find((x) => x.id === school.conf)!.name}. Day ${c.day} of the invented season.`}><Badge kind="sample">Invented</Badge></Head>
      <Guess title="What this team is likely short of">
        {open.length ? <ul>{open.map((n) => <li key={n.position} className="rowline flex items-center gap-3 py-2"><Pos p={n.position} /><span>{n.returning} of {n.target} wanted are still on the team with a year left, so {n.open} {n.open === 1 ? "spot is" : "spots are"} likely open.</span></li>)}</ul> : <p>No open spots in this sport.</p>}
      </Guess>
      {fits.length ? (
        <Card title="Players in the portal who fit">
          <ul>{fits.map((f) => <li key={f.athlete.id} className="rowline py-2"><Link href={playerHref(f.athlete.id)} className="font-semibold">{f.athlete.first} {f.athlete.last}</Link> <span className="muted">{f.athlete.position}, {CLASS_WORD[f.athlete.cls] ?? f.athlete.cls}</span><div className="muted">{f.athlete.elig_left} {f.athlete.elig_left === 1 ? "year" : "years"} left, {f.need.open} open at {f.need.position}.</div></li>)}</ul>
        </Card>
      ) : null}
      <div className="grid items-start gap-5 lg:grid-cols-2">{list("Left for the portal", moves.departures, true)}{list("Arrivals", moves.arrivals, false)}</div>
      <Card title="Roster by position and class">
        <div className="scroll">
          <table className="w-full">
            <thead><tr><th className="text-left">Position</th>{CLASSES.map((k) => <th key={k} className="text-right" title={CLASS_WORD[k]}><span className="hidden md:inline">{CLASS_WORD[k]}</span><span className="md:hidden">{k}</span></th>)}<th className="text-right">All</th><th className="text-right">Wanted</th></tr></thead>
            <tbody>{matrix.map((m) => <tr key={m.position}><td>{m.position}</td>{CLASSES.map((k) => <td key={k} className="text-right">{m.counts[k]}</td>)}<td className="text-right font-bold">{m.total}</td><td className="text-right">{m.target}</td></tr>)}</tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
