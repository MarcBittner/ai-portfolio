import Link from "@/components/Link";
import { Badge, Card, Empty, Head } from "@/components/kit/ui";
import { CONFERENCES, SCHOOLS } from "@/lib/domain";
import { LEVELS, realTeams } from "@/lib/real";
import { openSpots } from "@/lib/teams";
import { ctx, sampleSport, teamHref } from "@/lib/ui";

export const metadata = { title: "Teams" };

export default async function Page({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  const q = String(sp.q ?? "").trim().slice(0, 40);
  const hit = (name: string) => name.toLowerCase().includes(q.toLowerCase());
  const sample = c.world === "sample";
  const spots = sample ? await openSpots(c.day, sampleSport(c.sport)) : null;
  const teams = sample
    ? SCHOOLS.map((s) => ({ id: s.id, name: s.name, conference: CONFERENCES.find((x) => x.id === s.conf)!.name, level: "", note: spots!.get(s.id)!.map((n) => n.position).join(", ") }))
    : (await realTeams(c.sport)).map((t) => ({ id: t.id, name: t.name, conference: t.conference ?? "No conference listed", level: t.level ?? "", note: "" }));
  const shown = teams.filter((t) => !q || hit(t.name) || hit(t.conference));
  const levels = LEVELS[c.sport];
  const groups = [...new Set(shown.map((t) => t.conference))].sort();
  return (
    <div className="stack">
      <Head title="Teams" lead="Who coaches a team, who came and went, and what is it short of?">{sample ? <Badge kind="sample">Invented</Badge> : null}</Head>
      <form className="flex flex-wrap items-end gap-2" action="/coach/teams">
        <label className="field grow sm:max-w-[360px]">Find a school or conference<input name="q" defaultValue={q} placeholder={sample ? "Lakeshore" : "Auburn"} /></label>
        <button className="btn" type="submit">Find</button>
        {q ? <Link href="/coach/teams" className="btn2">Show all</Link> : null}
      </form>
      {groups.length ? (
        sample ? (
          <div className="grid items-start gap-4 md:grid-cols-2 xl:grid-cols-3">
            {groups.map((g) => (
              <Card key={g} title={g}>
                <ul>{shown.filter((t) => t.conference === g).map((t) => <li key={t.id} className="rowline"><Link href={teamHref(t.id)} className="flex min-h-[36px] items-center justify-between gap-3 py-1 font-semibold">{t.name}<span className="text-right text-[13px] font-normal text-calc">{t.note ? `Likely short at ${t.note}` : "No open spots"}</span></Link></li>)}</ul>
              </Card>
            ))}
          </div>
        ) : levels.map((level) => ({ level, list: shown.filter((t) => t.level === level) })).filter((x) => x.list.length).map(({ level, list }) => (
          <Card key={level} title={level} aside={`${list.length} ${list.length === 1 ? "school" : "schools"}`}>
            {[...new Set(list.map((t) => t.conference))].sort().map((g) => (
              <section key={g} className="rowline grid gap-x-6 gap-y-1 py-3 md:grid-cols-[170px_minmax(0,1fr)]">
                <h3 className="md:leading-[34px]">{g}</h3>
                <ul className="flex flex-wrap gap-x-5">{list.filter((t) => t.conference === g).map((t) => <li key={t.id}><Link href={teamHref(t.id)} className="inline-flex min-h-[34px] items-center">{t.name}</Link></li>)}</ul>
              </section>
            ))}
          </Card>
        ))
      ) : <Empty title="No school by that name">Try part of the name, or switch the sport at the top.</Empty>}
    </div>
  );
}
