import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Empty, Pos, Seg } from "@/components/kit/ui";
import { day, early, type SP } from "@/lib/askreal";
import { sb } from "@/lib/db";
import { REPORTED } from "@/lib/law";
import { ok } from "@/lib/queries";
import { CYCLE, LEVELS, realTeams, type RPortal } from "@/lib/real";
import { playerHref, teamHref, type Ctx } from "@/lib/ui";
import { GROUPS, feedHref, pick } from "./groups";

const PAGE = 60;

export async function RealFeed({ c, sp }: { c: Ctx; sp: SP }) {
  const group = pick(sp.group, GROUPS[c.sport].map((g) => g[0]));
  const level = pick(sp.level, LEVELS[c.sport]);
  const following = sp.show === "following";
  const page = Math.min(100, Math.max(1, Number(sp.page) || 1));
  const db = await sb();
  const [teams, follows] = await Promise.all([
    realTeams(c.sport),
    db.from("follows").select("ref").eq("visitor", c.vid).eq("kind", "team").then(ok<{ ref: string }>),
  ]);
  const mine = new Set(follows.map((f) => f.ref).filter((r) => r.startsWith(c.sport === "football" ? "fb:" : "mb:")));
  let q = db.from("r_portal").select("*", { count: "exact" }).eq("sport", c.sport).eq("cycle", CYCLE[c.sport]).not("entered", "is", null);
  const positions = GROUPS[c.sport].find((g) => g[0] === group)?.[2];
  if (positions) q = q.in("pos", positions);
  if (level) q = q.in("origin_team_id", teams.filter((t) => t.level === level).map((t) => t.id));
  if (following) {
    const ids = mine.size ? [...mine].join(",") : "none";
    q = q.or(`origin_team_id.in.(${ids}),dest_team_id.in.(${ids})`);
  }
  const res = await q.order("entered", { ascending: false }).order("name").range((page - 1) * PAGE, page * PAGE - 1);
  if (res.error) throw new Error(res.error.message);
  const rows = (res.data ?? []) as RPortal[];
  const total = res.count ?? 0;
  const days = Array.from(new Set(rows.map((r) => r.entered!)));
  const href = (next: Record<string, string>) => feedHref({ group, level, show: following ? "following" : "", ...next });
  const school = (id: string | null, name: string | null) => (id && teams.some((t) => t.id === id) ? <Link href={teamHref(id)}>{name}</Link> : name ?? "a school not named");

  return (
    <>
      <div className="flex flex-col items-start gap-2.5">
        <div className="flex flex-wrap gap-2">
        <Seg label="Which schools" items={[{ label: "Everyone", href: href({ show: "" }), on: !following }, { label: `Schools you follow (${mine.size})`, href: href({ show: "following" }), on: following }]} />
          <Seg label="Position group" items={[["", "All positions"], ...GROUPS[c.sport]].map(([k, label]) => ({ label: label as string, href: href({ group: k as string }), on: group === k }))} />
          <Seg label="Level he left" items={["", ...LEVELS[c.sport]].map((l) => ({ label: l || "All levels", href: href({ level: l }), on: level === l }))} />
        </div>
        <p className="muted !max-w-none">{total.toLocaleString("en-US")} {early(c.sport) ? `portal reports. ${REPORTED.note}` : "portal entries. Each day is the day he entered; our source does not give the day he chose a school."}</p>
      </div>
      {days.length ? days.map((d) => (
        <section key={d} className="card">
          <h2>{early(c.sport) ? `Reported ${day(d)}` : `Entry reported ${day(d)}`}</h2>
          <ul className="mt-1.5">
            {rows.filter((r) => r.entered === d).map((r) => (
              <li key={r.id} className="rowline grid grid-cols-[42px_minmax(0,1fr)_auto] items-center gap-x-3 py-2 md:grid-cols-[42px_minmax(0,1fr)_minmax(0,1.2fr)_120px]">
                <Pos p={r.pos ?? "?"} />
                <span className="min-w-0 text-[15.5px]">{r.player_id ? <Link className="font-bold" href={playerHref(r.player_id)}>{r.name}</Link> : <b>{r.name}</b>}</span>
                <span className="col-start-2 row-start-2 min-w-0 text-[14.5px] md:col-start-3 md:row-start-1">From {school(r.origin_team_id, r.origin_name)}{r.dest_name ? <> to <b>{school(r.dest_team_id, r.dest_name)}</b></> : null}</span>
                <span className="col-start-3 row-span-2 row-start-1 justify-self-end md:col-start-4 md:row-span-1">{r.origin_team_id && teams.some((t) => t.id === r.origin_team_id) ? (
                  <Act url="/api/follow" body={{ kind: "team", ref: r.origin_team_id, on: !mine.has(r.origin_team_id) }} label={mine.has(r.origin_team_id) ? "Unfollow school" : "Follow school"} className="btn-quiet !text-[13.5px]" />
                ) : null}</span>
              </li>
            ))}
          </ul>
        </section>
      )) : <Empty title={following && !mine.size ? "You follow no schools yet" : "Nothing matches"}>{following && !mine.size ? "Open Everyone and choose \"Follow school\" on any row." : <Link href="/coach/feed">Show everything</Link>}</Empty>}
      <div className="flex flex-wrap gap-2">
        {page > 1 ? <Link className="btn2 btn-sm" href={href({ page: String(page - 1) })}>Newer entries</Link> : null}
        {page * PAGE < total ? <Link className="btn2 btn-sm" href={href({ page: String(page + 1) })}>Earlier entries</Link> : null}
      </div>
    </>
  );
}
