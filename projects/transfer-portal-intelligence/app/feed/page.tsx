import Link from "next/link";
import { sb } from "@/lib/db";
import { feedEvents, memberIds, ok, type FeedEvent } from "@/lib/queries";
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
  const c = await sb();
  const follows = await c.from("follows").select("kind, ref").eq("visitor", vid).then(ok<{ kind: string; ref: string }>);
  const teamRefs = follows.filter((f) => f.kind === "team").map((f) => f.ref);
  const listRefs = follows.filter((f) => f.kind === "list").map((f) => Number(f.ref)).filter((n) => Number.isInteger(n));
  const teams = teamRefs.length ? await c.from("schools").select("ref:id, name").in("id", teamRefs).order("name").then(ok<{ ref: string; name: string }>) : [];
  const lists = listRefs.length ? await c.from("lists").select("id, name, filters").eq("visitor", vid).in("id", listRefs).order("name").then(ok<{ id: number; name: string; filters: Record<string, unknown> }>) : [];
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
        <Link href="/feed?show=following" className={mode === "following" ? "on" : ""}>Following ({teams.length} {teams.length === 1 ? "team" : "teams"}, {lists.length} {lists.length === 1 ? "list" : "lists"})</Link>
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
