import Link from "@/components/Link";
import { notFound } from "next/navigation";
import { clockFact, REPORTED, REPORTED_BEFORE_WINDOW, WINDOWS } from "@/lib/law";
import { coachCame, coachReason, CYCLE, needs, portalRows, realTeam, searchReal, POSITIONS_REAL, type RNeed, type RPortal } from "@/lib/real";
import { playerHref, teamHref, type Ctx } from "@/lib/ui";
import { Mark, SRC, day } from "../kit/fact";
import { Badge, Card, Empty, Pos } from "../kit/ui";
import { cap, CLASS_WORD, posWord, reasonsFor } from "./words";

export async function TeamReal({ id, c }: { id: string; c: Ctx }) {
  const team = await realTeam(id);
  if (!team) notFound();
  const sport = team.sport;
  const [portal, roster, short] = await Promise.all([portalRows(sport, CYCLE[sport], { team: id, limit: 300 }), searchReal({ sport, team: id }, 200), needs(sport, { team: id, limit: 12 })]);
  const departures = portal.filter((p) => p.origin_team_id === id), arrivals = portal.filter((p) => p.dest_team_id === id);
  const football = sport === "football";
  const early = departures.some((p) => REPORTED_BEFORE_WINDOW(sport, p.entered));
  // The basketball season is on, so one year on the clock is this one.
  const last = (p: (typeof roster.rows)[number]) => (c.law === "signed" && !football ? p.clock_left === 1 : clockFact(p.clock_left, p.cls, c.law).tone === "warn");
  const order = [...POSITIONS_REAL[sport], null] as (string | null)[];
  const groups = order.map((pos) => ({ pos, list: roster.rows.filter((p) => (pos ? p.pos === pos : !p.pos || !POSITIONS_REAL[sport].includes(p.pos))) })).filter((g) => g.list.length);
  const ending = roster.rows.filter(last);
  const by = SRC[team.coach_src ?? "calc"];
  const lastCoach = /it was (.+?)\.$/.exec(team.coach_note ?? "")?.[1];
  const moveRow = (p: RPortal, out: boolean) => {
    const other = out ? { id: p.dest_team_id, name: p.dest_name } : { id: p.origin_team_id, name: p.origin_name };
    const reported = REPORTED_BEFORE_WINDOW(sport, p.entered);
    return (
      <li key={p.id} className="rowline flex items-start justify-between gap-3 py-2">
        <div className="min-w-0">
          {p.player_id ? <Link href={playerHref(p.player_id)} className="font-semibold">{p.name}</Link> : <b>{p.name}</b>} <span className="muted">{p.pos ?? ""}</span>
          <div className="muted">{other.name ? <>{out ? "To" : "From"} {other.id ? <Link href={teamHref(other.id)}>{other.name}</Link> : other.name}</> : out ? "No new school recorded" : "Earlier school not recorded"}</div>
        </div>
        <span className="muted shrink-0 text-right">{p.entered ? <>{reported ? "Reported" : "Entry reported"} {day(p.entered)}</> : "No date"}</span>
      </li>
    );
  };
  const moves = (title: string, list: RPortal[], out: boolean, none: string) => (
    <section>
      <h3 className="!text-[17px]">{title} <span className="num text-muted">{list.length || ""}</span></h3>
      {list.length ? (
        <>
          <ul className="mt-1">{list.slice(0, 5).map((p) => moveRow(p, out))}</ul>
          {list.length > 5 ? <details><summary className="btn2 btn-sm mt-1.5 inline-flex cursor-pointer list-none">Show {list.length - 5} more</summary><ul className="mt-1">{list.slice(5).map((p) => moveRow(p, out))}</ul></details> : null}
        </>
      ) : <p className="mt-1 text-[14.5px] text-muted">{none}</p>}
    </section>
  );
  const top = short.slice(0, 3), more = short.slice(3);
  const need = (n: RNeed) => (
    <li key={n.pos} className="rowline grid grid-cols-[44px_minmax(0,1fr)] gap-x-3 py-3">
      <Pos p={n.pos} />
      <div className="min-w-0">
        <p className="font-display text-[18px] font-bold leading-tight text-deep">{cap(posWord(n.pos, true))} <span className="ml-1 align-[2px]"><Badge kind="calc">{n.band === "likely" ? "Likely" : "Possible"}</Badge></span></p>
        <ul className="mt-1 text-[14.5px]">{reasonsFor(n.reasons, true).slice(0, 2).map((r) => <li key={r}>{r}</li>)}</ul>
      </div>
    </li>
  );
  const changed = team.coach_changed && football;
  return (
    <div className="stack">
      <p><Link href="/coach/teams">All teams</Link></p>
      <header className="overflow-hidden rounded-lg border border-line bg-card shadow-card">
        <div className="h-2" style={{ background: team.color ?? "#0b2a20" }} />
        <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3 p-4 md:p-6">
          <div className="min-w-0"><h1>{team.name}</h1><p className="lead">{[team.nickname, team.conference, team.level, [team.city, team.state].filter(Boolean).join(", ")].filter(Boolean).join(". ")}</p></div>
          {team.coach ? (
            <div className="md:text-right">
              <p className="label">{coachCame(team)?.recent ? `Head coach since ${coachCame(team)!.month}` : team.coach_changed && coachCame(team) ? `Head coach, new since ${coachCame(team)!.month}` : "Head coach"}</p>
              <p className="font-display text-[20px] font-bold leading-tight">{team.coach}</p>
              <p className="muted mt-0.5"><Mark by={by.by} size={13} /> {by.label}{team.coach_as_of ? `, ${day(team.coach_as_of)}` : ""}</p>
            </div>
          ) : (
            <div className="md:text-right">
              <p className="label">Head coach</p>
              <p className="font-display text-[20px] font-bold leading-tight text-unknown">Unknown</p>
              <p className="muted mt-0.5"><Mark by="unknown" size={13} /> Our source has no coaches for 2026-27 yet{lastCoach ? `. In 2025-26: ${lastCoach}` : ""}</p>
            </div>
          )}
        </div>
      </header>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <div className="guess md:!p-5">
          <h2 className="!text-calc">What {team.name} may look for</h2>
          <p className="muted mt-1">Worked out by us for the window of {WINDOWS[sport].text}.{changed ? ` ${coachReason(team) ?? "The head coach is new."} That counts toward every position.` : ""}</p>
          {short.length ? (
            <>
              <ul className="mt-1.5">{top.map(need)}</ul>
              {more.length ? <details><summary className="btn2 btn-sm mt-2 inline-flex cursor-pointer list-none">Show {more.length} more {more.length === 1 ? "position" : "positions"}</summary><ul className="mt-1">{more.map(need)}</ul></details> : null}
            </>
          ) : <p className="mt-2">We see no strong sign that this team will look for any one position.</p>}
          <p className="muted mt-3"><Link href="/coach/needs#proof">How often this is right</Link></p>
        </div>
        <div className="card flex flex-col gap-5">
          {moves(football ? "Reported for the portal" : "Left through the portal", departures, true, "Nobody recorded for this cycle.")}
          {moves("Arrivals", arrivals, false, football ? `Nobody yet. The window is ${WINDOWS.football.text}.` : "Nobody recorded for this cycle.")}
          {early ? <p className="muted border-t border-line pt-3">{REPORTED.note}</p> : null}
        </div>
      </div>
      {roster.rows.length ? (
        <Card title="Roster by position" aside={`${roster.total} listed`}>
          <p className="mb-3 !max-w-none text-[14.5px]">{ending.length ? (c.law === "signed" ? `${ending.length} are likely out of years under the new law.` : `${ending.length} seniors and graduates are likely in their last season.`) : "Nobody on this roster is listed in a last season."}</p>
          <div className="grid items-start gap-x-6 gap-y-4 md:grid-cols-2 xl:grid-cols-3">
            {groups.map((g) => (
              <section key={g.pos ?? "none"}>
                <h3 className="flex items-center gap-2 border-b-2 border-line pb-1">{g.pos ? <Pos p={g.pos} /> : null}{g.pos ? posWord(g.pos, true).replace(/^./, (x) => x.toUpperCase()) : "No position listed"} <span className="muted num">{g.list.length}</span></h3>
                <ul>
                  {[...g.list].sort((a, b) => Number(last(b)) - Number(last(a)) || a.name.localeCompare(b.name)).map((p) => (
                    <li key={p.id} className="rowline flex items-center justify-between gap-2 py-1.5 text-[14.5px]">
                      <Link href={playerHref(p.id)} className="min-w-0">{p.name}</Link>
                      <span className="flex shrink-0 flex-col items-end"><span className={last(p) ? "font-bold text-warn" : "text-muted"}>{CLASS_WORD[p.cls ?? ""] ?? "Class unknown"}{last(p) ? ", last season likely" : ""}</span>{p.status === "portal" ? <Badge kind="portal">{football ? REPORTED.badge : "In the portal"}</Badge> : null}</span>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        </Card>
      ) : <Empty title="No roster for this team">Our source has no public roster for it this season.</Empty>}
    </div>
  );
}
