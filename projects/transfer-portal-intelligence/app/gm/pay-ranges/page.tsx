import Link from "@/components/Link";
import { Invented } from "@/components/gm/Invented";
import { Card, Head, Seg } from "@/components/kit/ui";
import { POS_WORD, roster, spotsOf, staying } from "@/lib/gm";
import { TIERS, usd } from "@/lib/priv";
import { counted, cut, group, METHODS, methodOf, MIN_GROUP, movement, type MethodKey, type Range } from "@/lib/payranges";
import { ctx } from "@/lib/ui";

type SP = { pos?: string; tier?: string; cut?: string; m?: string };
const addr = (p: SP) => `/gm/pay-ranges?${new URLSearchParams(Object.entries(p).filter(([, v]) => v) as [string, string][])}`;
const cap = (s: string) => s.replace(/^./, (x) => x.toUpperCase());

/** Round steps for the scale, about four of them. */
const ticks = (max: number) => { const step = [10, 25, 50, 100, 200, 250, 500, 1000].find((x) => max / x <= 5) ?? 2000; return Array.from({ length: Math.floor(max / step) + 1 }, (_, i) => i * step); };
const COLS = "md:grid md:grid-cols-[minmax(0,240px)_minmax(0,1fr)] md:gap-x-5";

function Scale({ max }: { max: number }) {
  return <div className={COLS} aria-hidden><span className="hidden md:block" /><div className="relative h-[20px]">{ticks(max).filter((t) => t < max * 0.93).map((t) => <span key={t} className="num absolute -translate-x-1/2 text-[12.5px] text-muted first:translate-x-0" style={{ left: `${(100 * t) / max}%` }}>{t ? usd(t) : "$0"}</span>)}</div></div>;
}
/** One row of the range chart: a bar from low to high, a line at the middle, and the figures written beside it. */
function RangeRow({ label, n, range, max, why, note, href, on }: { label: string; n: number; range: Range | null; max: number; why: string | null; note?: string; href?: string; on?: boolean }) {
  const at = (v: number) => (100 * v) / max;
  const head = <><b className="block leading-snug">{label}</b><span className="block text-[13px] text-muted">{range?.n ?? n} {(range?.n ?? n) === 1 ? "contract" : "contracts"}{note ? `, ${note}` : ""}</span></>;
  const right = range ? at(range.high) < 56 : true;
  return (
    <li className={`border-t border-line/70 ${COLS} ${on ? "bg-accentsoft/60" : ""}`}>
      {href ? <Link href={href} scroll={false} aria-current={on ? "true" : undefined} className="block px-2 py-2.5 text-ink no-underline hover:underline">{head}</Link> : <div className="px-2 py-2.5">{head}</div>}
      <div className="relative min-h-[46px] max-md:pb-1">
        {ticks(max).map((t) => <span key={t} aria-hidden className="absolute inset-y-0 w-px bg-line/70" style={{ left: `${(100 * t) / max}%` }} />)}
        {range ? (
          <div className="absolute inset-0 flex items-center" role="img" aria-label={`${label}: low ${usd(range.low)}, middle ${usd(range.mid)}, high ${usd(range.high)}`}>
            <span className="absolute h-[22px] rounded-[4px] bg-accent/40" style={{ left: `${at(range.low)}%`, width: `${Math.max(0.8, at(range.high) - at(range.low))}%` }} />
            <span className="absolute h-[30px] w-[4px] -translate-x-1/2 rounded bg-accent" style={{ left: `${at(range.mid)}%` }} />
            <span className="num absolute whitespace-nowrap px-2.5 text-[13px] leading-tight" style={right ? { left: `${at(range.high)}%` } : { right: `${100 - at(range.low)}%`, textAlign: "right" }}>
              <b className="block font-display text-[16px]">{usd(range.mid)}</b><span className="text-muted">{usd(range.low)} to {usd(range.high)}</span>
            </span>
          </div>
        ) : <p className="relative m-1.5 rounded-md border border-dashed border-[#b9c5bd] bg-card px-3 py-1.5 text-[14px] text-muted">{why ?? `Not enough players to show a range: ${n} of the ${MIN_GROUP} needed.`}</p>}
      </div>
    </li>
  );
}

export default async function Page({ searchParams }: { searchParams: Promise<SP> }) {
  const [sp, c] = await Promise.all([searchParams, ctx()]);
  const team = await roster(c);
  const sport = c.sport, spots = spotsOf(sport).map((s) => s.pos);
  const method: MethodKey = methodOf(sp.m), m = METHODS[method];
  const pos = spots.includes(sp.pos ?? "") ? sp.pos! : sport === "football" ? "OL" : "PG";
  const tier = /^[0-3]$/.test(sp.tier ?? "") ? Number(sp.tier) : 1;
  const by = sp.cut === "year" ? "year" : "level";
  const base: SP = { pos, tier: String(tier), cut: by, m: method === "1.1" ? "1.1" : "" };
  const groups = TIERS.map((label, i) => ({ label, ...group(sport, method, pos, i) }));
  const cuts = cut(sport, method, pos, tier, by);
  const max = Math.max(50, ...[...groups, ...cuts].map((g) => g.range?.high ?? 0)) * 1.06;
  const own = team.filter(staying);
  const mine = TIERS.map((label) => {
    const men = own.filter((x) => x.tier === label);
    const priced = men.flatMap((x) => { const r = group(sport, method, x.pos, TIERS.indexOf(label)).range; return r ? [{ pay: x.pay, mid: r.mid }] : []; });
    return { label, count: men.length, priced: priced.length, pay: priced.reduce((a, x) => a + x.pay, 0), market: priced.reduce((a, x) => a + x.mid, 0) };
  });
  const moves = TIERS.map((label, i) => ({ label, ...movement(sport, method, pos, i) }));

  const paid = mine.reduce((a, t) => a + t.pay, 0), market = mine.reduce((a, t) => a + t.market, 0), gap = paid - market;
  const wide = Math.max(1, ...mine.map((t) => Math.abs(t.pay - t.market)));
  const moved = (i: number) => { const t = moves[i], d = t.now && t.then ? t.now.mid - t.then.mid : 0; return d ? `${d > 0 ? "up" : "down"} ${usd(Math.abs(d))} in 30 days` : undefined; };
  return (
    <div className="stack">
      <Head title="Pay ranges" lead="What do players at a position usually get? Always a group, never one player." />
      <Card tour="ranges">
        <nav aria-label="Position" className="mb-4 flex flex-wrap gap-1.5">
          {spots.map((p) => <Link key={p} href={addr({ ...base, pos: p })} scroll={false} aria-current={p === pos ? "true" : undefined} className={`inline-flex min-h-[36px] min-w-[46px] items-center justify-center rounded-md border px-2 text-[14px] font-bold no-underline ${p === pos ? "border-deep bg-deep text-white" : "border-[#b9c5bd] text-ink"}`}>{p}</Link>)}
        </nav>
        <p className="!max-w-none font-display text-[24px] font-extrabold leading-tight text-deep md:text-[30px]">
          {groups[tier].range ? <>{cap(POS_WORD[pos])}, {TIERS[tier].toLowerCase()}: usually {usd(groups[tier].range!.low)} to {usd(groups[tier].range!.high)} a year.</> : <>{cap(POS_WORD[pos])}, {TIERS[tier].toLowerCase()}: too few contracts to say.</>}
        </p>
        <p className="mb-4 mt-1.5 text-[14.5px] text-muted">Half of all contracts lie inside the bar. The line is the middle one. Press a tier to look closer.</p>
        <Scale max={max} />
        <ul className="border-b border-line/70">
          {groups.map((g, i) => <RangeRow key={g.label} label={g.label} n={g.n} range={g.range} max={max} why={null} note={moved(i)} href={addr({ ...base, tier: String(i) })} on={i === tier} />)}
        </ul>
        <div className="mb-3 mt-7 flex flex-wrap items-center justify-between gap-3">
          <h2>{TIERS[tier]}, by {by === "level" ? "size of the program's budget" : "class when he signed"}</h2>
          <Seg label="Cut by" items={[{ href: addr({ ...base, cut: "level" }), label: "Program budget", on: by === "level" }, { href: addr({ ...base, cut: "year" }), label: "Class", on: by === "year" }]} />
        </div>
        <ul className="border-b border-line/70">{cuts.map((r) => <RangeRow key={r.label} label={r.label} n={r.n} range={r.range} max={max} why={r.why} />)}</ul>
      </Card>

      <Card title="Your team against the market">
        <p className="!max-w-none text-[16px]">Next season you pay <b className="num">{usd(paid)}</b>. The middle of the market for the same places is <b className="num">{usd(market)}</b>. {Math.abs(gap) < 5 ? "You are level." : <b>You are {usd(Math.abs(gap))} {gap > 0 ? "above" : "below"}.</b>}</p>
        <ul className="mt-3">
          {mine.map((t) => {
            const diff = t.pay - t.market;
            return (
              <li key={t.label} className="rowline grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-5 gap-y-1 py-2.5 md:grid-cols-[minmax(0,240px)_minmax(0,1fr)_130px]">
                <span className="leading-snug"><b className="block">{t.label}</b><span className="block text-[13px] text-muted">{t.count} {t.count === 1 ? "player" : "players"}{t.priced && t.priced < t.count ? `, ${t.count - t.priced} without a range left out` : ""}</span></span>
                <span className="relative h-[18px] max-md:order-3 max-md:col-span-2" aria-hidden>
                  <span className="absolute inset-y-[-6px] left-1/2 w-px bg-[#8fa297]" />
                  {t.priced ? <span className={`absolute inset-y-0 rounded-[3px] ${diff > 0 ? "bg-flag" : "bg-accent"}`} style={{ width: `${(46 * Math.abs(diff)) / wide}%`, ...(diff > 0 ? { left: "50%" } : { right: "50%" }) }} /> : null}
                </span>
                <span className="num text-right font-semibold">{!t.priced ? <span className="font-normal text-muted">{t.count ? "No range" : "Nobody"}</span> : Math.abs(diff) < 5 ? "Level" : `${usd(Math.abs(diff))} ${diff > 0 ? "above" : "below"}`}</span>
              </li>
            );
          })}
        </ul>
      </Card>

      <details className="card">
        <summary className="cursor-pointer font-semibold">What counts as a contract, and when no range is shown</summary>
        <dl className="mt-4 grid gap-x-8 gap-y-3 text-[14.5px] md:grid-cols-2">
          <div><dt className="label">What counts</dt><dd>{m.counts}</dd></div>
          <div><dt className="label">How old it may be</dt><dd>{m.age} {counted(sport, method).length} invented {sport === "football" ? "football" : "basketball"} contracts meet this.</dd></div>
          <div><dt className="label">What is left out</dt><dd>{m.out}</dd></div>
          <div><dt className="label">When a range is shown</dt><dd>From {MIN_GROUP} contracts up. A smaller group shows no figure, and neither does an answer that would let you work one out by subtraction.</dd></div>
        </dl>
        <p className="mt-3 text-[14px]">You are reading {m.name}. <Link href={addr({ ...base, m: method === "1.2" ? "1.1" : "" })} scroll={false}>See the ranges by Method {method === "1.2" ? "1.1" : "1.2"}</Link>, so that an older answer can always be found again.</p>
      </details>
      <Invented />
    </div>
  );
}
