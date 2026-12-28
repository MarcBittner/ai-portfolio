import { Act } from "@/components/Act";
import { Invented } from "@/components/gm/Invented";
import { Card, Head, Pos } from "@/components/kit/ui";
import { byPosition, CONFERENCE, POS_WORD, roster, SCHOOL, thinnest } from "@/lib/gm";
import { read } from "@/lib/store";
import { ctx } from "@/lib/ui";

const Lock = () => <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden className="shrink-0 text-pine"><rect x="2.5" y="7" width="11" height="7.5" rx="1.6" fill="currentColor" /><path d="M5 7V4.8a3 3 0 0 1 6 0V7" stroke="currentColor" strokeWidth="1.7" fill="none" /></svg>;

/** The program's page as an agency gets it, once without and once with the setting on. */
function Seen({ now, on, sport, men, wanted }: { now: boolean; on: boolean; sport: string; men: number; wanted: string[] }) {
  return (
    <section className={`rounded-lg border-2 bg-card ${now ? "border-accent" : "border-dashed border-[#b9c5bd]"}`}>
      <div className={`flex min-h-[40px] flex-wrap items-center justify-between gap-2 rounded-t-md px-4 py-2 text-[14px] font-semibold ${now ? "bg-accent text-white" : "bg-soft text-muted"}`}><span>{now ? "What agencies see now" : on ? "If you share" : "If you stop sharing"}</span></div>
      <div className="p-4 md:p-5">
        <h3 className="!text-[21px]">{SCHOOL.name}</h3>
        <p className="muted">{CONFERENCE}, {sport}</p>
        <p className="mt-3 border-t border-line pt-3 text-[15px]">{men} players on the public roster</p>
        <div className={`mt-3 min-h-[104px] rounded-md p-3.5 ${on ? "bg-accentsoft" : "border border-dashed border-[#b9c5bd]"}`}>
          {on ? <><p className="font-display text-[18px] font-bold text-deep">{wanted.length ? "Looking for" : "Looking for nobody right now"}</p><ul className="mt-2 flex flex-wrap gap-x-4 gap-y-2">{wanted.map((p) => <li key={p} className="inline-flex items-center gap-2"><Pos p={p} /><span className="font-semibold first-letter:uppercase">{POS_WORD[p]}</span></li>)}</ul></>
            : <p className="text-muted">Nothing about whom you are looking for.</p>}
        </div>
      </div>
    </section>
  );
}

export default async function Page() {
  const c = await ctx();
  const [team, program] = await Promise.all([roster(c), read("program")]);
  const spots = byPosition(c.sport, team), on = program.shareNeeds, wanted = thinnest(spots).slice(0, 3).map((w) => w.pos);
  const men = spots.reduce((a, s) => a + s.now.length, 0), sport = c.sport === "football" ? "football" : "men's basketball";
  const views = [<Seen key="off" now={!on} on={false} sport={sport} men={men} wanted={wanted} />, <Seen key="on" now={on} on sport={sport} men={men} wanted={wanted} />];
  return (
    <div className="stack">
      <Head title="What agents may see" lead="What can an agency learn about us, and who decides?" />
      <Card>
        <div className="mb-5 flex flex-wrap items-center justify-between gap-x-8 gap-y-3">
          <div>
            <p className="font-display text-[26px] font-extrabold leading-tight text-deep">{on ? "Agencies see which positions you need." : "Agencies see only what is public."}</p>
            <p className="mt-1 text-muted">You decide. It starts off, and nobody but the program can turn it on.</p>
          </div>
          <Act op="program.share" input={{ on: !on }} label={on ? "Stop sharing" : "Share the positions we need"} className={on ? "btn2" : "btn"} />
        </div>
        <div className="grid gap-4 md:grid-cols-2">{on ? views.reverse() : views}</div>
        <p className="muted mt-3 !max-w-none">The positions are the ones with the most open spots next season. No numbers, no money, no names.</p>
      </Card>
      <section className="rounded-lg bg-moss px-5 py-4">
        <h2 className="!text-[18px]">Never shown to anybody, whatever you choose</h2>
        <ul className="mt-3 grid gap-x-6 gap-y-2.5 text-[15px] font-semibold sm:grid-cols-2 lg:grid-cols-4">
          {["What you search for", "Your lists and saved players", "Your board and its reasons", "Budget, pay, offers and plans"].map((t) => <li key={t} className="flex items-center gap-2"><Lock />{t}</li>)}
        </ul>
      </section>
      <Invented />
    </div>
  );
}
