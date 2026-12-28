import Link from "@/components/Link";
import { Invented } from "@/components/gm/Invented";
import { Card, Head, Pos } from "@/components/kit/ui";
import { day } from "@/components/kit/fact";
import { KIND, MoneyBar, SlotKey, Slots } from "@/components/gm/Slots";
import { byPosition, changes, CLASS_WORD, comingUp, money, POS_WORD, roster, SCHOOL, staying, sum, thinnest, type Man, type PosRow } from "@/lib/gm";
import { dayDate } from "@/lib/domain";
import { TIERS, usd } from "@/lib/priv";
import type { FeedEvent } from "@/lib/queries";
import { ctx, playerHref } from "@/lib/ui";

const said = (e: FeedEvent) => {
  const who = `${e.first} ${e.last}, ${e.position}`;
  if (e.kind === "entered") return e.from_id === "s1" ? `${who}, entered the portal.` : `${who}, entered the portal from ${e.from_name}.`;
  if (e.kind === "committed") return e.to_id === "s1" ? `${who}, committed to you.` : `${who}, committed to ${e.to_name}.`;
  if (e.kind === "withdrew") return `${who}, withdrew from the portal.`;
  if (e.kind === "agent_signed") return `${who}, signed with an agency.`;
  return `${who}, left his agency.`;
};

function Players({ row, team }: { row: PosRow; team: Man[] }) {
  const list = team.filter((m) => m.pos === row.pos).sort((a, b) => TIERS.indexOf(a.tier) - TIERS.indexOf(b.tier) || b.pay - a.pay);
  const freed = sum(list.filter((m) => m.where === "out" || m.runsOut));
  return (
    <div className="mb-3 rounded-lg bg-soft p-3 md:p-4">
      <ul>
        {list.map((m) => (
          <li key={m.id} className="rowline flex flex-wrap items-baseline gap-x-4 gap-y-0.5 py-2">
            <span className="min-w-[180px] flex-1"><Link href={playerHref(m.id)} className="font-semibold">{m.name}</Link> <span className="muted">{m.tier}</span></span>
            <span className="muted md:w-[210px]">{CLASS_WORD[m.cls]}, {m.years}</span>
            <span className="text-[13.5px] md:w-[190px]">
              {m.where === "out" ? <b className="text-warn">Leaving, {usd(m.pay)} freed</b> : m.runsOut ? <b className="text-warn">Likely done in spring</b> : m.where === "in" ? "Arriving, promised" : m.signed ? "Signed for next season" : "Promised for next season"}
            </span>
            <span className="num ml-auto w-[70px] text-right font-display font-bold">{usd(m.pay)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 !max-w-none text-[14px]">{freed ? <><b>{usd(freed)}</b> is freed by those who leave or finish. </> : "Nobody here leaves or finishes in spring. "}{row.open ? <>{row.open} open {row.open === 1 ? "spot" : "spots"} at {POS_WORD[row.pos]}. <Link href={`/gm/plan?pos=${row.pos}`} className="font-semibold">Plan a signing here</Link></> : "No open spot here."}</p>
    </div>
  );
}

const cap = (t: string) => t.replace(/^./, (x) => x.toUpperCase());
/** "1 starter and 3 in rotation" */
const tiersOf = (men: Man[]) => TIERS.map((t, i) => ({ n: men.filter((m) => m.tier === t).length, w: ["all-league", "starter", "rotation", "depth"][i] })).filter((x) => x.n).map((x) => `${x.n} ${x.w}${x.w === "starter" && x.n > 1 ? "s" : ""}`).join(", ") || "Nobody yet";

export default async function Page({ searchParams }: { searchParams: Promise<{ pos?: string }> }) {
  const [sp, c] = await Promise.all([searchParams, ctx()]);
  const [team, feed] = await Promise.all([roster(c), changes(c)]);
  const spots = byPosition(c.sport, team), m = money(c.sport, team), thin = thinnest(spots);
  const news = feed.filter((e) => e.day === c.day).slice(0, 4);
  const now = team.filter((x) => x.where !== "out"), spring = now.filter((x) => x.runsOut);
  // Seniors whom the five-year clock keeps: the reason why the same roster costs more on the day the law is signed.
  const stay = c.law === "signed" ? now.filter((x) => x.cls === "SR" && !x.runsOut).length : 0;
  const open = spots.reduce((s, r) => s + r.open, 0);
  // Where the team is thinnest stands first; filled positions close the list.
  const order = [...thin, ...spots.filter((r) => !r.open)];
  return (
    <div className="stack">
      <Head title="Budget and roster" lead="Can we afford him, and where are we thin?"><Link href="/gm/plan" className="btn">Plan a signing</Link></Head>
      <section className="flex flex-wrap items-baseline gap-x-4 gap-y-1.5 rounded-lg border-l-4 border-flag bg-card px-4 py-3" aria-label="What changed since last night">
        <h2 className="!text-[16px]">Since last night</h2>
        {news.length ? <ul className="flex min-w-0 flex-1 basis-[280px] flex-col gap-1">{news.map((e, i) => <li key={i}><Link href={playerHref(e.athlete_id)}>{said(e)}</Link></li>)}</ul>
          : <p className="min-w-0 flex-1 basis-[280px] !max-w-none">Nothing new about your players. <b>Coming up:</b> {comingUp(c)}</p>}
        <span className="muted">{day(dayDate(c.day))}</span>
      </section>
      <Card tour="tiers">
        <p className="!max-w-none font-display text-[24px] font-extrabold leading-tight text-deep md:text-[32px]">
          {m.free >= 0 ? <>{usd(m.free)} is free for next season</> : <>Next season is {usd(-m.free)} over budget</>}{open ? <>, and {open} {open === 1 ? "spot is" : "spots are"} open.</> : "."}
        </p>
        <p className="mb-3.5 mt-1.5 !max-w-none text-[15px] text-muted">{SCHOOL.name} {c.sport === "football" ? "football" : "men's basketball"} pays its players {usd(m.budget)} a year. {spring.length} of {now.length} are likely in their last season, which frees {usd(sum(spring))} in spring.</p>
        {stay ? <p className="mb-4 !max-w-none rounded-md bg-flagsoft px-3.5 py-2.5 text-[15px]"><b>The new law is switched on.</b> {stay} {stay === 1 ? "senior" : "seniors"} would likely have a year left, so {stay === 1 ? "he stays" : "they stay"} in the budget. Under today&apos;s rule {stay === 1 ? "he is" : "they are"} done in spring.</p> : null}
        <MoneyBar big budget={m.budget} parts={[
          { key: "signed", label: "Signed", v: m.signed, cls: KIND.signed },
          { key: "promised", label: "Promised, not signed", v: m.promised, cls: KIND.promised },
          m.free < 0 ? { key: "over", label: "Over budget", v: -m.free, cls: "bg-bad" } : { key: "free", label: "Free", v: m.free, cls: KIND.open },
        ]} />

        <div className="mt-7 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
          <h2>Next season, thinnest position first</h2>
          <SlotKey />
        </div>
        <ul className="mt-2">
          {order.map((r) => {
            const isOpen = sp.pos === r.pos, next = r.now.filter(staying).sort((a, b) => TIERS.indexOf(a.tier) - TIERS.indexOf(b.tier) || Number(b.signed) - Number(a.signed)), out = r.now.filter((x) => x.runsOut).length;
            return (
              <li key={r.pos} className="rowline">
                <Link href={isOpen ? "/gm" : `/gm?pos=${r.pos}`} scroll={false} aria-expanded={isOpen} className={`-mx-2 grid min-h-[58px] grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 rounded-md px-2 py-2.5 text-ink no-underline hover:bg-soft md:grid-cols-[minmax(0,240px)_minmax(0,1fr)_minmax(0,170px)_70px_84px] ${isOpen ? "bg-soft" : ""}`}>
                  <span className="flex items-center gap-2.5"><Pos p={r.pos} /><span className="leading-snug"><b className="block">{cap(POS_WORD[r.pos])}</b><span className="block text-[13px] text-muted">{tiersOf(next)}</span></span></span>
                  <span className="max-md:order-3"><Slots men={next.map((x) => ({ key: x.id, tier: x.tier, name: x.name, kind: x.signed ? "signed" : "promised" }))} open={r.open} label={`${next.length} of ${r.target} places filled`} /></span>
                  <span className="text-[13.5px] text-muted max-md:order-5 max-md:col-span-2 max-md:-mt-1">{out ? `${out} likely ${out === 1 ? "leaves" : "leave"} in spring` : <span className="max-md:hidden">Nobody leaves in spring</span>}</span>
                  <span className="num text-right font-display text-[16px] font-bold max-md:order-4">{usd(sum(next))}</span>
                  <span className="text-right max-md:order-2">{r.open ? <b className="rounded bg-flagsoft px-2 py-1 text-[14px] text-[#5e4300]">{r.open} open</b> : <span className="muted">Filled</span>}</span>
                </Link>
                {isOpen ? <Players row={r} team={team} /> : null}
              </li>
            );
          })}
        </ul>
        <p className="muted mt-3">Press a position to see its players and what each one costs.</p>
      </Card>
      <Invented />
    </div>
  );
}
