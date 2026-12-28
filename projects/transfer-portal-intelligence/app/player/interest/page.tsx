import type { Metadata } from "next";
import Link from "@/components/Link";
import { Card, Head, SampleTag } from "@/components/kit/ui";
import { hero, levelIn, lookers, num, on } from "@/lib/me";
import { ctx } from "@/lib/ui";

export const metadata: Metadata = { title: "Interest" };

const at = (l: string) => (/major$/.test(l) ? l.toLowerCase() : `in the ${l}`);
const plural = (n: number, one: string) => `${n} ${n === 1 ? one : `${one}s`}`;
/** One program: a filled mark when it saved the page, an open one when it only looked. */
const Dot = ({ saved }: { saved: boolean }) => (
  <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden>
    <circle cx="15" cy="15" r="12.6" className={saved ? "fill-accent stroke-accent" : "fill-accentsoft stroke-accent/50"} strokeWidth="1.6" />
    {saved ? <path d="M11 8.6h8v12.6l-4-3-4 3z" fill="#fff" /> : null}
  </svg>
);

export default async function Page() {
  const c = await ctx(), h = await hero(c), { me, id } = h, week = Math.floor((c.day - 1) / 7);
  const levels = lookers(id, c.sport, c.day);
  const looked = levels.reduce((s, l) => s + l.looked, 0), saved = levels.reduce((s, l) => s + l.saved, 0);
  const most = [...levels].sort((a, b) => b.looked - a.looked)[0], top = [...levels].sort((a, b) => b.saved - a.saved)[0];
  const first = me.film.find((f) => f.shown), plays = me.claimed && first ? num(`${id}play${week}${first.title}`, Math.ceil(looked * 0.35), Math.ceil(looked * 0.7)) : 0;
  return (
    <div className="stack">
      <Head title="Interest" lead={`Is anybody looking at me? The week to ${on(c.day)}.`}><SampleTag /></Head>
      <Card>
        <p className="!max-w-none font-display text-[24px] font-extrabold leading-tight text-deep md:text-[32px]">{plural(looked, "program")} looked at your page, and {saved ? `${saved} saved it.` : "nobody has saved it yet."}</p>
        <p className="mt-1.5 !max-w-none text-[16px] text-muted">{saved ? `Most looks came from ${levelIn(most.label)}. ${top.saved === saved ? (saved === 1 ? `The one that saved you is ${at(top.label)}.` : `All who saved you are ${at(top.label)}.`) : `${top.saved} of those who saved you ${top.saved === 1 ? "is" : "are"} ${at(top.label)}.`}` : `Most looks came from ${levelIn(most.label)}.`}</p>
        <ul className="mt-6">
          {levels.map((l) => (
            <li key={l.label} className="rowline grid items-center gap-x-6 gap-y-2 py-4 md:grid-cols-[150px_minmax(0,1fr)_170px]">
              <b className="font-display text-[18px]">{l.label}</b>
              <span className="flex flex-wrap gap-1.5" role="img" aria-label={`${plural(l.looked, "program")} looked, ${l.saved} saved`}>{Array.from({ length: l.looked }, (_, i) => <Dot key={i} saved={i < l.saved} />)}</span>
              <span className="num text-[14.5px] text-muted md:text-right"><b className="text-ink">{l.looked}</b> looked, <b className="text-ink">{l.saved}</b> saved</span>
            </li>
          ))}
        </ul>
        <p className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[13.5px] text-muted"><span className="inline-flex items-center gap-1.5"><Dot saved={false} />A program that looked</span><span className="inline-flex items-center gap-1.5"><Dot saved />A program that saved your page</span></p>
      </Card>
      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Why levels, and never a name">
          <p>Coaches may not recruit you before you are in the portal, and a name here would read like an invitation. So you see how high the interest reaches, and no more. No program learns who else looked.</p>
        </Card>
        <Card title="What they open">
          {plays && first ? <><p><b>{plays} of the {looked}</b> played the clip you put first, <b>{first.title}</b>. The others stopped at your statistics.</p><Link className="btn2 mt-3" href="/player/film">Choose what plays first</Link></>
            : <><p>Your statistics. There is no film on your page yet, and film is what a coach opens next.</p><Link className="btn2 mt-3" href={me.claimed ? "/player/film" : "/player"}>{me.claimed ? "Show a clip" : "Claim your page"}</Link></>}
        </Card>
      </div>
    </div>
  );
}
