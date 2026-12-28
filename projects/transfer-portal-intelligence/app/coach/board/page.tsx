import Link from "@/components/Link";
import { BoardColumns } from "@/components/study/BoardColumns";
import { WhoWeHave } from "@/components/study/WhoWeHave";
import { CLASS_WORD } from "@/components/study/words";
import { Act } from "@/components/Act";
import { day } from "@/components/kit/fact";
import { allSample } from "@/components/find/SampleSearch";
import { Badge, Card, Head, Pos, Seg } from "@/components/kit/ui";
import { find, reason } from "@/lib/askreal";
import { POSITIONS } from "@/lib/domain";
import { WINDOWS } from "@/lib/law";
import { GM_SCHOOL } from "@/lib/priv";
import { cardsByIds } from "@/lib/queries";
import { POSITIONS_REAL, searchReal, stat } from "@/lib/real";
import { read } from "@/lib/store";
import { teamFits, teamNeeds } from "@/lib/teams";
import { ctx, isReal, playerHref, sampleSport, type Ctx } from "@/lib/ui";

export const metadata = { title: "Our board" };

interface Idea { id: string; name: string; pos: string; from: string; why: string }
const PICKS = [["OL", "newest"], ["DL", "stat"], ["QB", "stat"]] as const;

/** Football: the portal reports. Basketball: its window opens in April, so players of this season who have moved once and start. */
async function realIdeas(sport: "football" | "basketball"): Promise<Idea[]> {
  if (sport === "basketball") {
    const found = await Promise.all(["G", "F", "C"].map((p) => find({ pos: [p], moves_min: 1, moves_max: 1, started: true, years: 1, level: ["High major"] }, sport, "unsigned", 5)));
    const seen = new Set<string>();
    const one = found.flatMap((f) => { const p = f.rows.find((x) => !seen.has(x.team_id)); if (p) seen.add(p.team_id); return p ? [p] : []; });
    return one.map((p) => ({ id: p.id, name: p.name, pos: p.pos ?? "", from: [p.team_name, CLASS_WORD[p.cls ?? ""]].filter(Boolean).join(", "), why: `${reason(p, undefined, undefined).replace(/\.$/, "")}. Moved once before` }));
  }
  const found = await Promise.all(PICKS.map(([pos, sort]) => searchReal({ sport, status: ["portal"], pos: [pos], level: ["Power Four"], sort }, 1)));
  return found.flatMap((f) => f.rows).map((p) => {
    const why = [p.gp ? `${p.gp} ${p.gp === 1 ? "game" : "games"} this season` : "", stat(p)?.toLowerCase(), p.weight ? `${p.weight} lb` : "", p.status_date ? `reported for the portal ${day(p.status_date)}` : ""].filter(Boolean).join(", ");
    return { id: p.id, name: p.name, pos: p.pos ?? "", from: [p.team_name, CLASS_WORD[p.cls ?? ""]].filter(Boolean).join(", "), why: why.charAt(0).toUpperCase() + why.slice(1) };
  });
}
/** Invented players: the ones who fit an open spot of the program. */
async function sampleIdeas(c: Ctx): Promise<Idea[]> {
  const sport = sampleSport(c.sport), fits = await teamFits(c.vid, c.day, GM_SCHOOL, sport, await teamNeeds(c.vid, c.day, GM_SCHOOL));
  const some = fits.length ? fits.slice(0, 3).map((f) => ({ a: f.athlete, open: f.need.open })) : (await allSample(c.vid, c.day, { sport, status: ["portal"], elig_min: 2 })).slice(0, 3).map((a) => ({ a, open: 0 }));
  return some.map(({ a, open }) => ({ id: a.id, name: `${a.first} ${a.last}`, pos: a.position, from: [a.origin_name ?? a.juco_school, CLASS_WORD[a.cls]].filter(Boolean).join(", "), why: `${a.elig_left} ${a.elig_left === 1 ? "year" : "years"} left${open ? `, and we will likely have ${open === 1 ? "a spot" : `${open} spots`} open at ${a.position}` : `, ${a.weight} pounds`}` }));
}
async function Ideas({ c }: { c: Ctx }) {
  const list = c.world === "sample" ? await sampleIdeas(c) : await realIdeas(c.sport);
  const why = c.world === "sample" ? "In the portal, at a position where our roster will likely be short." : c.sport === "basketball" ? `Among the most starts this season at high major programs. Each moved once and likely has a year left. They are on rosters. The window is ${WINDOWS.basketball.text}, and nobody calls them before their school has filed an entry.` : "Three from Power Four programs who are reported for the portal.";
  return (
    <Card title={list.length ? "Nobody is on the board yet. Start with one of these" : "Nobody is on the board yet"}>
      {list.length ? <p className="muted mb-1 !max-w-none">{why}</p> : <p>Open a player, say why he matters and press &quot;Add to our board&quot;. <Link href="/coach/search">Find a player</Link></p>}
      <ul>
        {list.map((p) => (
          <li key={p.id} className="rowline grid grid-cols-[42px_minmax(0,1fr)] items-center gap-x-3 gap-y-1.5 py-3 sm:grid-cols-[42px_minmax(0,1fr)_auto]">
            <span className="self-start pt-0.5"><Pos p={p.pos} /></span>
            <span className="min-w-0"><Link href={playerHref(p.id)} className="font-display text-[17px] font-bold">{p.name}</Link> <span className="text-muted">{p.from}</span><span className="block text-[14.5px]">{p.why}.</span></span>
            <span className="col-start-2 sm:col-start-3"><Act op="board.add" input={{ id: p.id, name: p.name, pos: p.pos, why: p.why }} label="Add to our board" busy="Adding" /></span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

export default async function Page({ searchParams }: { searchParams: Promise<{ pos?: string; have?: string }> }) {
  const [c, sp, board] = await Promise.all([ctx(), searchParams, read("board")]);
  const sample = c.world === "sample";
  const prefix = c.sport === "football" ? "fb:" : "mb:";
  let items = board.items.filter((i) => isReal(i.id) !== sample);
  if (sample && items.length) {
    const ok = new Set((await cardsByIds(c.day, items.map((i) => i.id))).filter((a) => a.sport === sampleSport(c.sport)).map((a) => a.id));
    items = items.filter((i) => ok.has(i.id));
  } else if (!sample) items = items.filter((i) => i.id.startsWith(prefix));
  const elsewhere = board.items.length - items.length;
  const all = sample ? POSITIONS[sampleSport(c.sport)].map((p) => p.pos as string) : POSITIONS_REAL[c.sport];
  const onBoard = all.filter((p) => items.some((i) => i.pos === p));
  const pos = sp.pos && onBoard.includes(sp.pos) ? sp.pos : "";
  const fallback = c.sport === "football" ? "OL" : sample ? all[0] : "G";
  const have = [sp.have, pos, onBoard[0], fallback].find((p) => p && all.includes(p)) ?? all[0];
  return (
    <div className="stack">
      <Head title="Our board" lead="Who is the staff looking at, and why is each one on the list?">{sample ? <Badge kind="sample">Invented</Badge> : null}<Link href="/coach/search" className="btn">Find a player</Link></Head>
      {items.length ? (
        <>
          {onBoard.length > 1 ? <Seg label="Position on the board" items={[{ href: "/coach/board", label: "All positions", on: !pos }, ...onBoard.map((p) => ({ href: `/coach/board?pos=${p}`, label: p, on: p === pos }))]} /> : null}
          <BoardColumns items={pos ? items.filter((i) => i.pos === pos) : items} />
        </>
      ) : null}
      {elsewhere ? <p className="muted">{elsewhere} more on the board {elsewhere === 1 ? "is" : "are"} in the other sport or among the {sample ? "real" : "invented"} players. Use the switches at the top to see them.</p> : null}
      {items.length ? <WhoWeHave c={c} pos={have} positions={all} /> : (
        <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,360px)]">
          <Ideas c={c} />
          <WhoWeHave c={c} pos={have} positions={all} />
        </div>
      )}
    </div>
  );
}
