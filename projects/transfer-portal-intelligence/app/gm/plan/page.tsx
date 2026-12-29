import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Invented } from "@/components/gm/Invented";
import { Offer, type Gap } from "@/components/gm/Offer";
import { KIND, Slots } from "@/components/gm/Slots";
import { Card, Empty, Head, Pos, Seg } from "@/components/kit/ui";
import { day, Fact } from "@/components/kit/fact";
import { dayDate } from "@/lib/domain";
import { byPosition, CLASS_WORD, money, PLAN_KEYS, planKey, plans, portal, POS_WORD, roster, spotsOf, staying, thinnest, type Man, type Plans } from "@/lib/gm";
import { transferFact } from "@/lib/law";
import { TIERS, usd } from "@/lib/priv";
import { group, tierIndex } from "@/lib/payranges";
import { read } from "@/lib/store";
import { ctx, playerHref } from "@/lib/ui";

type SP = { pos?: string; id?: string; plan?: string; q?: string };
const addr = (p: SP) => `/gm/plan?${new URLSearchParams(Object.entries(p).filter(([, v]) => v) as [string, string][])}`;

/** The rule on transfers with his own past in front of it. */
function transferOf(man: Man, law: "unsigned" | "signed") {
  const moved = man.past.startsWith("Moved"), t = transferFact(moved ? 1 : 0, law, man.cls, moved);
  if (law === "unsigned") return moved ? t : { ...t, note: `${man.past}. If the new law is signed, he gets one free transfer, and a move made in 2026-27 uses it.` };
  return { ...t, note: moved ? t.note : `${man.past}. Enrolling with you would use it.` };
}

export default async function Page({ searchParams }: { searchParams: Promise<SP> }) {
  const [sp, c] = await Promise.all([searchParams, ctx()]);
  const [team, pool, saved] = await Promise.all([roster(c), portal(c), plans(c)]);
  const key = planKey(sp.plan), spots = byPosition(c.sport, team), m = money(c.sport, team);
  const known = new Map([...team, ...pool].map((x) => [x.id, x]));
  const inPlan = (p: Plans[keyof Plans]) => p.flatMap((s) => { const man = known.get(s.id); return man && pool.some((x) => x.id === s.id) ? [{ man, offer: s.offer }] : []; });
  const picked = pool.find((x) => x.id === sp.id);
  const names = spotsOf(c.sport).map((s) => s.pos);
  const pos = picked?.pos ?? (names.includes(sp.pos ?? "") ? sp.pos! : thinnest(spots).find((s) => pool.some((x) => x.pos === s.pos))?.pos ?? names[0]);
  const q = (sp.q ?? "").trim().toLowerCase().slice(0, 40);
  const list = pool.filter((x) => (q ? x.name.toLowerCase().includes(q) : x.pos === pos));
  const man = picked ?? list[0];
  const board = man ? await read("board") : null;

  const mine = inPlan(saved[key]), others = mine.filter((s) => s.man.id !== man?.id);
  const have = (p: string, more: Man[]) => [...team.filter((x) => x.pos === p && staying(x)), ...more.filter((x) => x.pos === p)];
  const before = man ? have(man.pos, others.map((s) => s.man)) : [];
  const after = man ? [...before, man] : [];
  const starter = (p: string) => group(c.sport, "1.2", p, 1).range?.mid ?? null;
  const gaps: Gap[] = man ? thinnest(spots.map((s) => ({ ...s, open: Math.max(0, s.target - have(s.pos, [...others.map((o) => o.man), man]).length) }))).map((s) => ({ pos: s.pos, word: POS_WORD[s.pos], open: s.open, mid: starter(s.pos) })) : [];
  const range = man ? group(c.sport, "1.2", man.pos, tierIndex(man.tier)).range : null;
  const current = saved[key].find((s) => s.id === man?.id);
  const transfer = man ? transferOf(man, c.law) : null;
  const target = spots.find((s) => s.pos === man?.pos)?.target ?? 0;
  const slots = [...before.map((x) => ({ key: x.id, tier: x.tier, name: x.name, kind: others.some((o) => o.man.id === x.id) || !x.signed ? "promised" as const : "signed" as const })), ...(man ? [{ key: man.id, tier: man.tier, name: man.name, kind: "new" as const }] : [])];
  const planned = PLAN_KEYS.some((k) => inPlan(saved[k]).length);

  return (
    <div className="stack">
      <Head title="Plan a signing" lead="If we offer him this, what is left for everybody else?">
        <Seg label="Which plan" items={PLAN_KEYS.map((k) => ({ href: addr({ plan: k, pos, id: man?.id }), label: `Plan ${k}`, on: k === key }))} />
      </Head>
      <div data-tour="plan" className="grid items-start gap-4 lg:grid-cols-[minmax(0,330px)_minmax(0,1fr)]">
        <Card title="In the portal today" aside={day(dayDate(c.day), false)} className="max-lg:order-2">
          <nav aria-label="Position" className="mb-2 flex flex-wrap gap-1.5">
            {names.map((p) => <Link key={p} href={addr({ plan: key, pos: p })} scroll={false} aria-current={!q && p === pos ? "true" : undefined} className={`inline-flex min-h-[34px] min-w-[42px] items-center justify-center rounded-md border px-2 text-[13.5px] font-bold no-underline ${!q && p === pos ? "border-deep bg-deep text-white" : "border-[#b9c5bd] text-ink"}`}>{p}</Link>)}
          </nav>
          <form action="/gm/plan" className="mb-2 flex gap-2">
            <input type="hidden" name="plan" value={key} />
            <input name="q" defaultValue={sp.q ?? ""} placeholder="Search by name" aria-label="Search by name" className="min-w-0 flex-1" />
            <button className="btn2">Search</button>
          </form>
          {list.length ? (
            <ul className="max-h-[520px] overflow-y-auto">
              {list.slice(0, 40).map((x) => (
                <li key={x.id} className="rowline">
                  <Link href={addr({ plan: key, pos: x.pos, id: x.id, q: sp.q })} scroll={false} aria-current={x.id === man?.id ? "true" : undefined} className={`flex min-h-[48px] items-center gap-2.5 rounded-md px-2 py-1.5 text-ink no-underline hover:bg-soft ${x.id === man?.id ? "bg-accentsoft" : ""}`}>
                    <Pos p={x.pos} />
                    <span className="min-w-0 flex-1 leading-snug"><b className="block">{x.name}</b><span className="muted block">{x.tier === TIERS[0] ? "All-league starter" : x.tier}, {CLASS_WORD[x.cls]}</span></span>
                    {saved[key].some((s) => s.id === x.id) ? <span className="badge b-committed">In plan</span> : null}
                  </Link>
                </li>
              ))}
            </ul>
          ) : <Empty title={q ? "Nobody by that name" : `No ${POS_WORD[pos]} in the portal today`}>Choose another position, or advance one day.</Empty>}
        </Card>

        {man ? (
          <Card>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line pb-3">
              <Pos p={man.pos} /><h2 className="!text-[24px]">{man.name}</h2>
              <span className="muted">{man.tier}, {CLASS_WORD[man.cls]}, {man.stat}</span>
              <Link href={playerHref(man.id)} className="ml-auto text-[14px] font-semibold">Open his page</Link>
            </div>
            <div className="mt-4"><Offer key={`${man.id}-${key}-${current?.offer ?? ""}`} id={man.id} plan={key} range={range} start={current?.offer ?? Math.max(10, Math.round((range?.mid ?? 50) / 10) * 10)} taken={m.signed + m.promised} others={others.reduce((a, s) => a + s.offer, 0)} budget={m.budget} gaps={gaps} inPlan={Boolean(current)} /></div>
            <div className="mt-6 grid gap-x-8 gap-y-3 border-t border-line pt-4 md:grid-cols-2">
              <div>
                <h3>{POS_WORD[man.pos].replace(/^./, (s) => s.toUpperCase())} next season with him</h3>
                <div className="mt-3"><Slots men={slots} open={Math.max(0, target - after.length)} label={`${after.length} of ${target} places filled with him`} /></div>
                <p className="mt-2 text-[14.5px]"><b>{after.length} of {target} places filled</b>, {before.length} without him. {after.length >= target ? "The position is full." : `${target - after.length} still open.`}</p>
                <div className="mt-3">
                  {board?.items.some((x) => x.id === man.id)
                    ? <p className="flex flex-wrap items-center gap-3"><b className="text-pine">On the staff&apos;s board</b><Link href="/coach/board">Open the board</Link></p>
                    : <Act op="board.add" input={{ id: man.id, name: man.name, pos: man.pos, why: `From the general manager's Plan ${key}`, by: "General manager" }} label="Put him on the staff's board" className="btn2" />}
                </div>
              </div>
              <div>
                <Fact label={c.law === "signed" ? "Free transfer" : "Limit on transfers"} value={transfer!.value} by="calc" who="Worked out by us from the law" note={transfer!.note} tone={transfer!.tone === "good" ? "good" : undefined} />
                <Fact label="Time left" value={man.years.replace(/^./, (s) => s.toUpperCase())} by="calc" who={c.law === "signed" ? "Worked out from the five-year clock" : "Worked out from his class"} />
              </div>
            </div>
          </Card>
        ) : <Card><Empty title="Choose a player">Press a name in the portal list to set an offer.</Empty></Card>}
      </div>

      {planned ? (
      <Card title="Your plans side by side" aside={`${usd(m.free)} free before any of them`}>
        <div className="grid gap-3 md:grid-cols-3">
          {PLAN_KEYS.map((k) => {
            const signings = inPlan(saved[k]), cost = signings.reduce((a, s) => a + s.offer, 0), left = m.free - cost;
            const open = spots.reduce((a, s) => a + Math.max(0, s.target - have(s.pos, signings.map((x) => x.man)).length), 0);
            return (
              <section key={k} className={`rounded-lg border-2 p-3.5 ${k === key ? "border-accent" : "border-line"}`}>
                <div className="flex min-h-[34px] items-center justify-between gap-2"><h3>Plan {k}</h3>{k === key ? <span className="muted">Open now</span> : <Link href={addr({ plan: k, pos })} scroll={false} className="inline-flex min-h-[34px] items-center text-[14px] font-semibold">Work on Plan {k}</Link>}</div>
                <p className={`num font-display text-[26px] font-extrabold leading-tight ${left < 0 ? "text-bad" : ""}`}>{left < 0 ? `${usd(-left)} over` : `${usd(left)} left`}</p>
                <span className="my-2 flex h-[12px] gap-[2px] overflow-hidden rounded-[4px]" aria-hidden><span className={KIND.signed} style={{ width: `${(100 * (m.signed + m.promised)) / m.budget}%` }} /><span className={KIND.new} style={{ width: `${Math.min(100, (100 * cost) / m.budget)}%` }} /><span className={`flex-1 ${KIND.open}`} /></span>
                <p className="muted">{signings.length ? `${signings.length} ${signings.length === 1 ? "signing" : "signings"} for ${usd(cost)}` : "Nobody in it yet"}, {open} {open === 1 ? "spot" : "spots"} still open</p>
                <ul className="mt-1">
                  {signings.map((s) => (
                    <li key={s.man.id} className="rowline flex items-center gap-2 py-1.5">
                      <Pos p={s.man.pos} />
                      <Link href={addr({ plan: k, pos: s.man.pos, id: s.man.id })} scroll={false} className="min-w-0 flex-1 truncate text-ink">{s.man.name}</Link>
                      <span className="num font-semibold">{usd(s.offer)}</span>
                      <Act op="gm.plan.remove" input={{ plan: k, id: s.man.id }} label="Remove" className="btn-quiet" />
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      </Card>
      ) : null}
      <Invented />
    </div>
  );
}
