import type React from "react";
import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Card, Empty, Pos } from "@/components/kit/ui";
import { ProgramPicker } from "@/components/study/ProgramPicker";
import { reasonsFor } from "@/components/study/words";
import { day, early, find, fromParams, posName, reason } from "@/lib/askreal";
import { sb } from "@/lib/db";
import { dayDate } from "@/lib/domain";
import { WINDOWS } from "@/lib/law";
import { CYCLE, needs, portalRows, realTeam, realTeams } from "@/lib/real";
import { read, type BoardItem } from "@/lib/store";
import { isReal, playerHref, teamHref, type Ctx } from "@/lib/ui";
import { realLists, sampleLists, stored, type ListCard } from "./lists";
import { sampleEvents, what } from "./SampleFeed";

const COLUMN: Record<BoardItem["column"], string> = { watching: "watching", talking: "talking", offer: "with an offer", signed: "signed" };
const cap = (s: string) => s.replace(/^./, (x) => x.toUpperCase());

function Board({ items }: { items: BoardItem[] }) {
  const by = (Object.keys(COLUMN) as BoardItem["column"][]).map((k) => [items.filter((i) => i.column === k).length, COLUMN[k]] as const).filter(([n]) => n);
  return (
    <Card title="Our board">
      {items.length ? (
        <>
          <p className="font-semibold">{items.length} {items.length === 1 ? "player" : "players"}: {by.map(([n, w]) => `${n} ${w}`).join(", ")}</p>
          <ul className="mt-1">{items.slice(0, 3).map((i) => <li key={i.id} className="rowline py-2"><Link href={playerHref(i.id)} className="font-semibold">{i.name}</Link><span className="muted block">{i.why}</span></li>)}</ul>
        </>
      ) : <p>Nobody is on it yet. Press &quot;Add to our board&quot; beside a name, and the whole staff sees him with the reason.</p>}
      <Link href="/coach/board" className="btn2 btn-sm mt-3">Open the board</Link>
    </Card>
  );
}
function Lists({ cards }: { cards: ListCard[] }) {
  return (
    <Card title="Smart lists" aside={<Link href="/coach/lists">See all</Link>}>
      <ul>
        {cards.slice(0, 3).map((l) => (
          <li key={l.key} className="rowline grid grid-cols-[minmax(52px,auto)_minmax(0,1fr)] items-center gap-3 py-2"><b className="num font-display text-[22px] font-extrabold leading-none text-accent">{l.total.toLocaleString("en-US")}</b><span><Link href={l.href} className="font-semibold">{l.name}</Link><span className="muted block">{l.why}</span></span></li>
        ))}
      </ul>
    </Card>
  );
}
const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "America/Los_Angeles" });
function windowText(sport: Ctx["sport"]): string {
  const w = WINDOWS[sport], until = (d: string) => Math.round((Date.parse(d) - Date.parse(today())) / 86400000), n = until(w.open);
  return n > 0 ? `opens in ${n} ${n === 1 ? "day" : "days"}` : until(w.close) >= 0 ? "is open now" : "is closed";
}
/** The one sentence of the day, on the dark band of the first page. */
function Band({ children, note }: { children: React.ReactNode; note: React.ReactNode }) {
  return (
    <section className="rounded-lg bg-deep p-4 text-white md:px-7 md:py-6">
      <p className="!max-w-none font-display text-[22px] font-extrabold leading-[1.15] md:text-[30px]">{children}</p>
      <p className="mt-2 !max-w-none text-[14.5px] text-white/80">{note}</p>
    </section>
  );
}

export async function RealToday({ c }: { c: Ctx }) {
  return c.sport === "basketball" ? <Hoops c={c} /> : <Football c={c} />;
}

/** The football window is a week away: who was reported last, the men who started most first. */
async function Football({ c }: { c: Ctx }) {
  const db = await sb();
  const rows = () => db.from("r_portal").select("pos, entered").eq("sport", "football").eq("cycle", CYCLE.football).not("entered", "is", null);
  const [board, mine, latest, lists, short, team] = await Promise.all([
    read("board"), stored(c.vid), rows().order("entered", { ascending: false }).limit(1), realLists(c),
    c.program.startsWith("fb:") ? needs("football", { team: c.program, limit: 3 }) : [], c.program.startsWith("fb:") ? realTeam(c.program) : null,
  ]);
  if (latest.error) throw new Error(latest.error.message);
  const items = board.items.filter((i) => i.id.startsWith("fb:"));
  const last = (latest.data?.[0] as { entered: string } | undefined)?.entered;
  if (!last) return <Empty title="No portal reports yet">See <Link href="/coach/search">all players</Link>.</Empty>;
  const own = Array.from(new Set([
    ...items.map((i) => i.pos),
    ...mine.filter((l) => l.filters.real && l.filters.sport === "football").flatMap((l) => fromParams(Object.fromEntries(new URLSearchParams(String(l.filters.params ?? "")))).pos ?? []),
  ].filter(Boolean)));
  const wanted = own.length ? own : short.map((n) => n.pos);
  const from = new Date(Date.parse(`${last}T12:00:00Z`) - 6 * 86400000).toISOString().slice(0, 10);
  const [found, week] = await Promise.all([
    find({ status: ["portal"], days: 0, ...(wanted.length ? { pos: wanted } : {}) }, "football", c.law, 6),
    rows().gte("entered", from).limit(1000),
  ]);
  if (week.error) throw new Error(week.error.message);
  const all = (week.data ?? []) as { pos: string | null; entered: string }[], count = all.filter((r) => r.entered === last).length;
  const counts = new Map<string, number>();
  for (const r of all) if (r.pos && r.pos !== "ATH") counts.set(r.pos, (counts.get(r.pos) ?? 0) + 1);
  const on = new Set(items.map((i) => i.id)), said = early("football") ? "reported for the portal" : "entered in the portal";
  const why = own.length ? "At the positions on your board and lists" : wanted.length ? `At the positions ${team?.name ?? "your team"} is likely to look for` : "Most starts first";
  return (
    <div className="stack">
      <Band note={<>The window {windowText("football")}, {WINDOWS.football.text}.{early("football") ? " Until then a report says that a player will enter, not that his school has filed it." : ""}</>}>{count} {count === 1 ? "player was" : "players were"} {said} on {day(last)}.</Band>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
        <div className="stack">
          <Card title="Who to look at first" aside={why}>
            {found.rows.length ? (
              <ul>
                {found.rows.map((p) => (
                  <li key={p.id} className="rowline grid grid-cols-[42px_minmax(0,1fr)] items-center gap-x-3 gap-y-1.5 py-2.5 sm:grid-cols-[42px_minmax(0,1fr)_auto]">
                    <span className="self-start pt-0.5"><Pos p={p.pos ?? "?"} /></span>
                    <span className="min-w-0"><Link className="font-display text-[17px] font-bold" href={playerHref(p.id)}>{p.name}</Link><span className="text-muted"> {p.team_name}</span><span className="block text-[14.5px]">{reason(p, undefined, found.starts[p.id], found.was[p.id])}</span></span>
                    <span className="col-start-2 sm:col-start-3">{on.has(p.id) ? <Link href="/coach/board" className="btn-quiet">On our board</Link> : <Act op="board.add" input={{ id: p.id, name: p.name, pos: p.pos ?? "", why: reason(p, undefined, found.starts[p.id], found.was[p.id]).replace(/\.$/, "") }} label="Add to our board" busy="Adding" />}</span>
                  </li>
                ))}
              </ul>
            ) : <p>Nobody new at these positions on {day(last)}.</p>}
            <Link href="/coach/feed" className="btn mt-3">See all {count} from that day</Link>
          </Card>
          <Card title="The last 7 days by position" aside={`${all.length.toLocaleString("en-US")} reports`}>
            <ul className="grid grid-cols-4 gap-2 sm:grid-cols-6">
              {[...counts].sort((a, b) => b[1] - a[1]).map(([p, n]) => (
                <li key={p}><Link href={`/coach/search?edited=1&status=portal&days=7&pos=${p}`} className="flex flex-col rounded-md bg-soft px-3 py-2 text-ink no-underline hover:bg-accentsoft" aria-label={`${n} ${posName(p)}`}><span className="text-[13.5px] font-semibold text-muted">{p}</span><b className="num font-display text-[24px] font-extrabold leading-none">{n}</b></Link></li>
              ))}
            </ul>
          </Card>
        </div>
        <div className="stack">
          <Board items={items} />
          <Lists cards={[...lists.saved, ...lists.ready]} />
          <Program c={c} name={team?.name} />
        </div>
      </div>
    </div>
  );
}
async function Program({ c, name }: { c: Ctx; name?: string }) {
  const teams = await realTeams(c.sport);
  return (
    <Card title="Your program">
      <p className="mb-2 text-[14.5px]">{name ? <><Link href={teamHref(c.program)} className="font-semibold">{name}</Link>. This page starts with the positions it is likely to look for.</> : "Say who you are, and this page starts with the positions your team is likely to look for."}</p>
      <ProgramPicker key={c.program + c.sport} chosen={name ? c.program : null} teams={teams.map((t) => ({ id: t.id, name: t.name, conference: t.conference }))} />
    </Card>
  );
}

/** Between windows nothing enters, so the page says what can be done before April. */
async function Hoops({ c }: { c: Ctx }) {
  const own = c.program.startsWith("mb:");
  const [board, lists, latest, short, teams, team] = await Promise.all([read("board"), realLists(c), portalRows("basketball", CYCLE.basketball, { limit: 4 }), own ? needs("basketball", { team: c.program, limit: 3 }) : needs("basketball", { pos: "G", limit: 3 }), realTeams("basketball"), own ? realTeam(c.program) : null]);
  const items = board.items.filter((i) => i.id.startsWith("mb:")), name = new Map(teams.map((t) => [t.id, t.name]));
  return (
    <div className="stack">
      <Band note={<>{WINDOWS.basketball.text}, the day after the final. Until then, see who is likely to look for what, and keep your lists ready.</>}>The basketball window {windowText("basketball")}.</Band>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
        <div className="stack">
          <div className="guess md:!p-5">
            <h2 className="!text-calc">{team ? `What ${team.name} may look for in April` : "Who is likely to look for guards in April"}</h2>
            <ol className="mt-1">
              {short.map((n) => (
                <li key={n.team_id + n.pos} className="rowline py-2.5"><Link href={teamHref(n.team_id)} className="font-display text-[17px] font-bold">{team ? cap(posName(n.pos)) : name.get(n.team_id)}</Link><span className="block text-[14.5px]">{reasonsFor(n.reasons, !!team)[0]}</span></li>
              ))}
            </ol>
            {short.length ? null : <p className="mt-2">We see no strong sign for any one position.</p>}
            <Link href="/coach/needs" className="btn mt-3">See every position</Link>
          </div>
          <Card title="The latest moves on record" aside={<Link href="/coach/feed">See all activity</Link>}>
            <ul>
              {latest.map((r) => (
                <li key={r.id} className="rowline grid grid-cols-[42px_minmax(0,1fr)] items-center gap-x-3 py-2.5"><Pos p={r.pos ?? "?"} /><span>{r.player_id ? <Link className="font-bold" href={playerHref(r.player_id)}>{r.name}</Link> : <b>{r.name}</b>}<span className="block text-[14.5px]">From {r.origin_name ?? "a school not named"}{r.dest_name ? ` to ${r.dest_name}` : ", no new school recorded"}. Entry reported {day(r.entered!)}.</span></span></li>
              ))}
            </ul>
          </Card>
        </div>
        <div className="stack">
          <Board items={items} />
          <Lists cards={[...lists.saved, ...lists.ready]} />
          <Program c={c} name={team?.name} />
        </div>
      </div>
    </div>
  );
}

export async function SampleToday({ c }: { c: Ctx }) {
  const [events, board, lists] = await Promise.all([sampleEvents(c), read("board"), sampleLists(c)]);
  const now = events.filter((e) => e.day === c.day), shown = (now.length ? now : events).slice(0, 8);
  const items = board.items.filter((i) => !isReal(i.id)), date = day(dayDate(c.day));
  return (
    <div className="stack">
      <Band note={<span className="flex flex-wrap items-center gap-x-4 gap-y-2.5"><span>Day {c.day} of an invented season.</span><Act op="day.advance" label="Advance one day" busy="Moving" className="btn btn-flag btn-sm" /></span>}>{now.length ? `${now.length} ${now.length === 1 ? "change" : "changes"} on ${date}.` : `Nothing changed on ${date}.`}</Band>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
        <Card title={now.length ? "What happened" : "The latest changes before that"}>
          <ul>
            {shown.map((e, i) => (
              <li key={`${e.athlete_id}-${e.kind}-${i}`} className="rowline grid grid-cols-[42px_minmax(0,1fr)] items-center gap-x-3 py-2.5"><Pos p={e.position} /><span><Link className="font-display text-[17px] font-bold" href={playerHref(e.athlete_id)}>{e.first} {e.last}</Link><span className="block text-[14.5px]">{what(e)}.</span></span></li>
            ))}
          </ul>
          <Link href="/coach/feed" className="btn mt-3">See all activity</Link>
        </Card>
        <div className="stack">
          <Board items={items} />
          <Lists cards={[...lists.saved, ...lists.ready]} />
        </div>
      </div>
    </div>
  );
}
