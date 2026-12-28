import Link from "@/components/Link";
import { CLASSES, SCHOOLS } from "@/lib/domain";
import { REPORTED } from "@/lib/law";
import { GM_SCHOOL } from "@/lib/priv";
import { realTeams, searchReal, feet } from "@/lib/real";
import { rosterMatrix } from "@/lib/teams";
import { playerHref, sampleSport, teamHref, type Ctx } from "@/lib/ui";
import { Badge, Card, Seg } from "../kit/ui";
import { ProgramPicker } from "./ProgramPicker";
import { CLASS_WORD, posWord } from "./words";

const RANK: Record<string, number> = { GR: 0, SR: 1, JR: 2, SO: 3, FR: 4 };

/** The present roster at one position, so a target stands beside what the team already has. */
export async function WhoWeHave({ c, pos, positions }: { c: Ctx; pos: string; positions: string[] }) {
  const seg = <div className="mb-3"><Seg label="Position on our roster" items={positions.map((p) => ({ href: `/coach/board?have=${p}`, label: p, on: p === pos }))} /></div>;
  if (c.world === "sample") {
    const school = SCHOOLS.find((s) => s.id === GM_SCHOOL)!;
    const matrix = await rosterMatrix(c.vid, c.day, school.id, sampleSport(c.sport));
    const row = matrix.find((m) => m.position === pos);
    return (
      <Card title="Who we have" aside={<>{school.name} <Badge kind="sample">Invented</Badge></>}>
        {seg}
        {row && row.total ? <ul>{CLASSES.filter((k) => row.counts[k]).map((k) => <li key={k} className="rowline flex justify-between py-1.5"><span>{CLASS_WORD[k]}</span><b className="num">{row.counts[k]}</b></li>)}<li className="flex justify-between py-1.5 font-bold"><span>On the roster today</span><span className="num">{row.total} of {row.target} wanted</span></li></ul> : <p className="muted">Nobody at this position on the roster.</p>}
      </Card>
    );
  }
  const teams = await realTeams(c.sport);
  const team = teams.find((t) => t.id === c.program);
  const pick = <ProgramPicker key={c.program + c.sport} chosen={team?.id ?? null} teams={teams.map((t) => ({ id: t.id, name: t.name, conference: t.conference }))} />;
  if (!team) return <Card title="Who we have"><p className="mb-2 text-[14.5px]">Say which program you are, and your roster at the same position stands beside the board.</p><div className="max-w-[420px]">{pick}</div></Card>;
  const { rows } = await searchReal({ sport: c.sport, team: team.id, pos: [pos] }, 60);
  const sorted = [...rows].sort((a, b) => (RANK[a.cls ?? ""] ?? 9) - (RANK[b.cls ?? ""] ?? 9) || (b.gs ?? b.gp ?? 0) - (a.gs ?? a.gp ?? 0) || a.name.localeCompare(b.name));
  return (
    <Card title="Who we have" aside={<Link href={teamHref(team.id)}>{team.name}</Link>}>
      {seg}
      <p className="muted mb-1">{sorted.length} {posWord(pos, sorted.length !== 1)} on the public roster.</p>
      <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(260px,100%),1fr))] gap-x-8">
        {sorted.map((p) => (
          <li key={p.id} className="flex border-b border-line/70 items-center justify-between gap-3 py-2">
            <div className="min-w-0"><Link href={playerHref(p.id)} className="font-semibold">{p.name}</Link><div className="muted">{[feet(p.height), p.weight ? `${p.weight} lb` : null, p.gs ? `${p.gs} starts` : p.gp ? `${p.gp} ${p.gp === 1 ? "game" : "games"}` : null].filter(Boolean).join(", ")}</div></div>
            <div className="text-right text-[14px]"><b>{CLASS_WORD[p.cls ?? ""] ?? "Class unknown"}</b>{p.status === "portal" ? <div><Badge kind="portal">{c.sport === "football" ? REPORTED.badge : "In the portal"}</Badge></div> : null}</div>
          </li>
        ))}
      </ul>
      <div className="mt-2">{pick}</div>
    </Card>
  );
}
