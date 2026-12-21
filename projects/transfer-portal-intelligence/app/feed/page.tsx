import Link from "next/link";
import { q } from "@/lib/db";
import { feedEvents, memberIds, type FeedEvent } from "@/lib/queries";
import { validateFilters } from "@/lib/filters";
import { view } from "@/lib/view";
import { Act } from "@/components/Act";
import { when } from "@/components/format";

type SP = Record<string, string | string[] | undefined>;

function text(e: FeedEvent) {
  switch (e.kind) {
    case "entered": return `entered the portal from ${e.from_name}`;
    case "committed": return `committed to ${e.to_name} (from ${e.from_name}; destination ${e.method === "rule" ? "linked by rules" : "approved by you"})`;
    case "withdrew": return "withdrew from the portal";
    case "agent_signed": return `signed with ${e.agent}`;
    case "agent_left": return "left agent representation";
  }
}

export default async function Page({ searchParams }: { searchParams: Promise<SP> }) {
  const sp = await searchParams;
  const { vid, day } = await view();
  const mode = sp.show === "following" ? "following" : "all";
  const teams = await q<{ ref: string; name: string }>("SELECT f.ref, s.name FROM follows f JOIN schools s ON s.id = f.ref WHERE f.visitor = $1 AND f.kind = 'team' ORDER BY s.name", [vid]);
  const lists = await q<{ id: number; name: string; filters: Record<string, unknown> }>("SELECT l.id, l.name, l.filters FROM follows f JOIN lists l ON f.kind = 'list' AND l.id = (CASE WHEN f.kind = 'list' THEN f.ref::int END) WHERE f.visitor = $1 AND f.kind = 'list' AND l.visitor = $1 ORDER BY l.name", [vid]);
  let ids: string[] = [];
  for (const l of lists) ids = ids.concat(await memberIds(vid, day, validateFilters(l.filters).filters));
  const events = await feedEvents(vid, day, mode === "all", teams.map((t) => t.ref), Array.from(new Set(ids)));
  const followed = new Set(teams.map((t) => t.ref));
  const followBtn = (id: string | null, name: string | null) =>
    id && name ? <Act url="/api/follow" body={{ kind: "team", ref: id, on: !followed.has(id) }} label={followed.has(id) ? `Unfollow ${name}` : `Follow ${name}`} className="sec" /> : null;
  return (
    <>
      <h1>Activity feed</h1>
      <p className="lead">Portal entries, commitments, withdrawals and agent changes up to the current day. Follow a team or a smart list and switch to Following to see only what touches them. Advance the day to run the next day&apos;s feeds.</p>
      <div className="tabs">
        <Link href="/feed" className={mode === "all" ? "on" : ""}>Everything</Link>
        <Link href="/feed?show=following" className={mode === "following" ? "on" : ""}>Following ({teams.length} teams, {lists.length} lists)</Link>
      </div>
      {teams.length ? <div className="chips">{teams.map((t) => <span className="chip" key={t.ref}>{t.name}</span>)}</div> : null}
      <div className="card">
        {events.length ? events.map((e, i) => (
          <div className="feedrow" key={`${e.athlete_id}-${e.kind}-${e.day}-${i}`}>
            <span className="d">{when(e.day)}</span>
            <span><Link href={`/athletes/${e.athlete_id}`}><b>{e.first} {e.last}</b></Link> <span className="muted">({e.sport} {e.position}, {e.cls})</span> {text(e)}</span>
            <span>{followBtn(e.from_id, e.from_name)} {followBtn(e.to_id, e.to_name)}</span>
          </div>
        )) : <p>{mode === "following" ? "Nothing yet for the teams and lists you follow. Follow a team from any row in Everything." : "No activity yet."}</p>}
      </div>
    </>
  );
}
