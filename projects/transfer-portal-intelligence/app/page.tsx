import Link from "@/components/Link";
import { Wordmark } from "@/components/Logo";
import { StartPath } from "@/components/Tour";
import { Mark, BY_TEXT, day, type By } from "@/components/kit/fact";
import { Pos } from "@/components/kit/ui";
import { CYCLE, portalRows, realCards, searchReal } from "@/lib/real";
import { LAW, WINDOWS } from "@/lib/law";
import { tours } from "@/lib/tours";
import { ctx, playerHref } from "@/lib/ui";

const AS_YOU = [
  { key: "coach", href: "/coach", title: "I run a program", who: "Coaches and staff", also: { href: "/gm", text: "General manager: budget and pay ranges" } },
  { key: "player", href: "/player", title: "I play", who: "Players and their families", also: null },
  { key: "agency", href: "/agency", title: "I'm an agent", who: "Agencies", also: null },
] as const;

export default async function Page() {
  const c = await ctx();
  const paths = await tours(c);
  const [open, line, latest] = await Promise.all([
    searchReal({ sport: "football", status: ["portal"] }, 1), searchReal({ sport: "football", status: ["portal"], pos: ["OL"], weight_min: 300 }, 1), portalRows("football", CYCLE.football, { limit: 12 }),
  ]);
  const ids = latest.flatMap((r) => (r.player_id ? [r.player_id] : [])).slice(0, 5);
  const cards = await realCards(ids);
  const answer: Record<string, React.ReactNode> = {
    coach: <><b className="num">{open.total.toLocaleString("en-US")}</b> football players are reported for the portal, with no new school recorded. <b className="num">{line.total}</b> of them are offensive linemen of 300 pounds or more.</>,
    player: <>Your page exists already, built from the public record. See it the way a coach sees it, and fix what's wrong.</>,
    agency: <>Which teams will be short at your client's position, and the public facts that say so.</>,
  };
  return (
    <div className="min-h-screen">
      <div className="bg-deep text-white">
        <div className="mx-auto max-w-page px-4 pb-12 pt-5 md:px-8 md:pb-16">
          <Wordmark />
          <div className="mt-9 grid gap-10 lg:mt-14 lg:grid-cols-[minmax(0,1.08fr)_minmax(0,.92fr)] lg:gap-14">
            <div>
              <h1 className="!text-white !text-[38px] md:!text-[56px]">Every transfer fact, and who said it.</h1>
              <p className="mt-4 max-w-[52ch] text-[17.5px] text-white/80">For football and men&apos;s basketball. Coaches decide in minutes, players control what is seen, agents show who they speak for. All from one record.</p>
              <h2 className="mt-9 !text-white">Who are you today?</h2>
              <div className="mt-3 flex flex-col gap-3">
                {AS_YOU.map((p, i) => (
                  <div key={p.key} className={`rounded-lg p-4 md:p-5 ${i === 0 ? "bg-flag text-deep" : "bg-white/[.08] text-white"}`}>
                    <Link href={p.href} className={`group flex items-center justify-between gap-4 no-underline ${i === 0 ? "text-deep" : "text-white"}`}>
                      <span><span className="block font-display text-[22px] font-extrabold leading-tight" style={{ fontStretch: "108%" }}>{p.title}</span><span className={`mt-1 block text-[15px] ${i === 0 ? "text-deep/85" : "text-white/75"}`}>{answer[p.key]}</span></span>
                      <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="shrink-0 transition-transform group-hover:translate-x-1"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
                    </Link>
                    {p.also ? <Link href={p.also.href} className="mt-2.5 inline-block text-[14.5px] font-semibold text-deep underline decoration-deep/40">{p.also.text}</Link> : null}
                  </div>
                ))}
              </div>
            </div>
            <div className="self-end">
              <div className="rounded-lg bg-card text-ink shadow-pop">
                <div className="flex items-baseline justify-between border-b border-line px-5 py-3.5"><h2>Newest portal reports</h2><span className="muted">Football, public record</span></div>
                <ul className="px-5">
                  {ids.map((id) => cards.find((x) => x.id === id)).filter((x) => !!x).map((x) => (
                    <li key={x.id} className="flex items-center gap-3.5 border-b border-line/70 py-3 last:border-0">
                      <Pos p={x.pos ?? "?"} />
                      <span className="min-w-0 flex-1"><Link href={playerHref(x.id)} className="font-semibold text-ink">{x.name}</Link><span className="block truncate text-[13.5px] text-muted">{x.team_name}{x.cls ? `, ${x.cls}` : ""}{x.weight ? `, ${x.weight} lb` : ""}</span></span>
                      <span className="whitespace-nowrap text-right text-[13.5px] text-muted">{day(x.status_date, false)} <Mark by="school" /></span>
                    </li>
                  ))}
                </ul>
                <div className="flex flex-wrap gap-x-4 gap-y-1.5 rounded-b-lg bg-soft px-5 py-3 text-[13px] text-muted">{(["school", "player", "calc", "unknown"] as By[]).map((b) => <span key={b} className="inline-flex items-center gap-1.5"><Mark by={b} size={13} />{BY_TEXT[b]}</span>)}</div>
              </div>
              <p className="mt-4 text-[14px] text-white/70">Football window: {WINDOWS.football.text}. Until it opens, these are reports that a player will enter. Men&apos;s basketball: {WINDOWS.basketball.text}. New transfer law: {LAW.statusLine.replace("Passed by Congress", "passed by Congress")}</p>
            </div>
          </div>
        </div>
      </div>
      <div className="mx-auto max-w-page px-4 py-10 md:px-8 md:py-12">
        <h2 className="!text-[24px]">Or start from a situation</h2>
        <p className="lead !mt-1">Three to four steps each. Every step points at one thing and says which problem it solves. Leave whenever you like, and you are in the full product. To watch a season move, open the invented players and press &quot;Advance one day&quot;.</p>
        <div className="mt-5 grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {paths.map((p) => (
            <StartPath key={p.key} path={p} className="flex flex-col items-start rounded-lg border border-line bg-card p-5 text-left shadow-card hover:border-pine">
              <span className="font-display text-[18px] font-bold leading-snug text-deep">{p.name}</span>
              <span className="mt-1 text-[14.5px] text-muted">{p.who}</span>
              <span className="mt-4 text-[14px] font-semibold text-pine">Start, {p.steps.length} steps</span>
            </StartPath>
          ))}
        </div>
      </div>
    </div>
  );
}
