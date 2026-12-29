import Link from "@/components/Link";
import { day } from "@/components/kit/fact";
import { Badge, Card, Head } from "@/components/kit/ui";
import { sb } from "@/lib/db";
import { REAL_AS_OF } from "@/lib/facts";
import { REPORTED, WINDOWS } from "@/lib/law";
import { FEED_LABEL } from "@/lib/pipeline";
import { feedSummary, rejectReasons } from "@/lib/pipelineq";
import { ctx } from "@/lib/ui";

export const metadata = { title: "Where the data comes from" };

const SOURCES = [
  { name: "SportsDataverse", url: "https://github.com/sportsdataverse", licence: "License: CC-BY 4.0, credit to SportsDataverse.", taken: "Rosters, season statistics, teams and coaches, both sports, 2020 to now. Includes NCAA roster facts: class, height, weight, home town, high school, games." },
  { name: "CollegeFootballData.com", url: "https://collegefootballdata.com", licence: "Terms of August 12, 2026: a reasonable part of the facts may be shown in a larger product. No bulk copy or download.", taken: "Football portal reports and entries from the 2021 cycle on, head coaches, team names." },
  { name: "CollegeBasketballData.com", url: "https://collegebasketballdata.com", licence: "Same terms as the football site.", taken: "Basketball portal entries from 2022 to 2026, rosters." },
];
const TABLES: [string, string][] = [["r_players", "Players"], ["r_teams", "Teams, both sports"], ["r_seasons", "Player seasons"], ["r_portal", "Portal reports and entries"]];
const RULES = [
  "Every fact shows who said it and since when.",
  "What nobody has said reads Unknown. We do not fill the gap.",
  "What we work out looks different from a fact, says likely and gives its reasons.",
  "A wrong fact goes to a person, who answers it. AI may suggest, a person approves.",
  "Beside a real name stand public facts only: no health, grades, pay, agent or messages, no score, and no guess about what he will do.",
];

export default async function Page() {
  const c = await ctx();
  const db = await sb();
  const [counts, feeds, reasons] = await Promise.all([
    Promise.all(TABLES.map(([t]) => db.from(t).select("*", { count: "exact", head: true }).then((r) => r.count))),
    feedSummary(c.day), rejectReasons(c.day),
  ]);
  return (
    <div className="stack">
      <Head title="Where the data comes from" lead="What is real here, who published it, and what we leave out on purpose." />
      <ul className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {TABLES.map(([t, label], i) => <li key={t} className="rounded-lg bg-deep px-4 py-3.5 text-white"><b className="num block font-display text-[28px] font-extrabold leading-none">{counts[i]?.toLocaleString("en-US") ?? "Unknown"}</b><span className="text-[14px] text-white/80">{label}</span></li>)}
      </ul>
      <Card title="Real players: three public sources" aside={`Read ${day(REAL_AS_OF)}`}>
        <ul>
          {SOURCES.map((s) => (
            <li key={s.name} className="rowline grid gap-x-5 gap-y-1 py-3 md:grid-cols-[230px_1fr]">
              <a href={s.url} rel="noreferrer" className="font-bold">{s.name}</a>
              <div><p className="!max-w-none">{s.taken}</p><p className="muted !max-w-none">{s.licence}</p></div>
            </li>
          ))}
        </ul>
        <p className="muted mt-2 !max-w-none">Years left, team needs and move-up figures are worked out by us from these. {REPORTED.note}</p>
        <p className="muted !max-w-none">The football window, {WINDOWS.football.text}: <a href={WINDOWS.football.url} rel="noreferrer">{WINDOWS.football.source}</a>.</p>
      </Card>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Card title="Five rules about facts">
          <ol className="list-decimal pl-5">{RULES.map((r) => <li key={r} className="py-1">{r}</li>)}</ol>
        </Card>
        <Card title="Not shown for real players">
          <p>Photos, logos, birth dates, injuries, grades and coursework, star ratings, betting figures, pay, agents, messages, and any sign that a player might leave.</p>
          <p className="muted mt-2">Some of these exist in the sources and are not taken. The screens that need private facts use invented players only, always marked.</p>
        </Card>
      </div>
      <Card title={`The invented season, day ${c.day}`} aside={<Badge kind="sample">Invented</Badge>}>
        <p className="mb-2 !max-w-none">Four made-up feeds arrive on their own schedules. Every row is checked, and a bad row is turned away with a reason before it can reach a player&apos;s page.</p>
        <table className="w-full">
          <thead><tr><th className="text-left">Feed</th><th className="text-right">Accepted</th><th className="text-right">Turned away</th></tr></thead>
          <tbody>{feeds.map((f) => <tr key={f.feed}><td>{FEED_LABEL[f.feed]}<span className="muted block">{f.lag === null ? "No run yet" : f.lag === 0 ? "Ran today" : `Ran ${f.lag} ${f.lag === 1 ? "day" : "days"} ago`}</span></td><td className="text-right">{f.accepted.toLocaleString("en-US")}</td><td className="text-right">{f.rejected.toLocaleString("en-US")}</td></tr>)}</tbody>
        </table>
        {reasons.length ? <><h3 className="mb-1 mt-4">Why rows were turned away</h3><ul>{reasons.slice(0, 5).map((r) => <li key={r.reason} className="rowline flex justify-between gap-4 py-1.5 text-[14.5px]"><span>{r.reason.charAt(0).toUpperCase() + r.reason.slice(1).replace("60-90 in", "60 to 90 inches")}</span><b className="num">{r.n}</b></li>)}</ul></> : null}
        <p className="muted mt-3"><Link href="/coach/review">The listings a person still has to check</Link></p>
      </Card>
    </div>
  );
}
