import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Empty, Pos, Seg } from "@/components/kit/ui";
import { day, type SP } from "@/lib/askreal";
import { sb } from "@/lib/db";
import { entryDate } from "@/lib/domain";
import { feedEvents, ok, type FeedEvent } from "@/lib/queries";
import { playerHref, sampleSport, teamHref, type Ctx } from "@/lib/ui";
import { GROUPS, feedHref, pick } from "./groups";

export function what(e: FeedEvent) {
  switch (e.kind) {
    case "entered": return `Entered the portal from ${e.from_name}`;
    case "committed": return `Committed to ${e.to_name}, from ${e.from_name}, ${e.method === "rule" ? "matched by rules" : "approved by you"}`;
    case "withdrew": return "Withdrew from the portal";
    case "agent_signed": return `Signed with ${e.agent}`;
    case "agent_left": return "Left his agent";
  }
}
export async function sampleEvents(c: Ctx, teams: string[] = [], all = true): Promise<FeedEvent[]> {
  const rows = await feedEvents(c.vid, c.day, all, teams, [], 200);
  return rows.filter((e) => e.sport === sampleSport(c.sport));
}

export async function SampleFeed({ c, sp }: { c: Ctx; sp: SP }) {
  const group = pick(sp.group, GROUPS[c.sport].map((g) => g[0]));
  const following = sp.show === "following";
  const follows = await (await sb()).from("follows").select("ref").eq("visitor", c.vid).eq("kind", "team").then(ok<{ ref: string }>);
  const mine = new Set(follows.map((f) => f.ref).filter((r) => !r.includes(":")));
  const positions = GROUPS[c.sport].find((g) => g[0] === group)?.[2];
  const events = following && !mine.size ? [] : (await sampleEvents(c, following ? [...mine] : [], !following)).filter((e) => !positions || positions.includes(e.position));
  const days = Array.from(new Set([c.day, ...events.map((e) => Math.max(0, e.day))])).sort((a, b) => b - a);
  const href = (next: Record<string, string>) => feedHref({ group, show: following ? "following" : "", ...next });
  const date = (d: number) => day(entryDate(d));

  return (
    <>
      <div className="flex flex-wrap gap-2">
        <Seg label="Which schools" items={[{ label: "Everyone", href: href({ show: "" }), on: !following }, { label: `Schools you follow (${mine.size})`, href: href({ show: "following" }), on: following }]} />
        <Seg label="Position group" items={[["", "All positions"], ...GROUPS[c.sport]].map(([k, label]) => ({ label: label as string, href: href({ group: k as string }), on: group === k }))} />
      </div>
      {following && !mine.size ? <Empty title="You follow no schools yet">Open Everyone and choose "Follow school" on any row.</Empty> : days.map((d) => {
        const rows = events.filter((e) => Math.max(0, e.day) === d);
        return (
          <section key={d} className={`card ${d === c.day ? "border-l-[6px] border-l-accent" : ""}`}>
            <h2>{d === c.day ? `What happened on ${date(d)}` : date(d)}</h2>
            {d === c.day ? <p className="muted">Day {c.day} of the invented season: {rows.length} {rows.length === 1 ? "change" : "changes"}{following ? " at schools you follow" : ""}.</p> : null}
            {rows.length ? (
              <ul className="mt-2">
                {rows.map((e, i) => (
                  <li key={`${e.athlete_id}-${e.kind}-${i}`} className="rowline grid grid-cols-[42px_minmax(0,1fr)_auto] items-center gap-x-3 py-2">
                    <Pos p={e.position} />
                    <span className="min-w-0"><Link className="text-[15.5px] font-bold" href={playerHref(e.athlete_id)}>{e.first} {e.last}</Link><span className="block text-[14.5px]">{what(e)}.{e.from_id ? <> <Link href={teamHref(e.from_id)} className="hidden md:inline">Open {e.from_name}</Link></> : null}</span></span>
                    {e.from_id ? <Act url="/api/follow" body={{ kind: "team", ref: e.from_id, on: !mine.has(e.from_id) }} label={mine.has(e.from_id) ? "Unfollow school" : "Follow school"} className="btn-quiet !text-[13.5px]" /> : null}
                  </li>
                ))}
              </ul>
            ) : <p className="mt-2 text-[14.5px]">Nothing new here on this day. Choose "Advance one day" to see the next one.</p>}
          </section>
        );
      })}
    </>
  );
}
