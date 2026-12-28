import { Act } from "@/components/Act";
import { Bars, Card } from "@/components/kit/ui";
import { cap, posWord } from "@/components/study/words";
import { day } from "@/lib/askreal";
import { dayDate } from "@/lib/domain";
import { sampleSport, type Ctx } from "@/lib/ui";
import { allSample } from "./SampleSearch";
import { sampleEvents } from "./SampleFeed";

export async function SampleTrends({ c }: { c: Ctx }) {
  const [events, inPortal] = await Promise.all([sampleEvents(c), allSample(c.vid, c.day, { sport: sampleSport(c.sport), status: ["portal"] })]);
  const of = (d: number, kind: string) => events.filter((e) => e.kind === kind && e.day === d).length;
  const days = Array.from({ length: c.day }, (_, i) => i + 1).slice(-14).map((d) => ({ label: day(dayDate(d)).replace(/, \d{4}/, ""), value: of(d, "entered") }));
  const counts = new Map<string, number>();
  for (const a of inPortal) counts.set(a.position, (counts.get(a.position) ?? 0) + 1);
  const pos = [...counts].sort((a, b) => b[1] - a[1]).map(([p, value]) => ({ label: cap(posWord(p, true)), value }));
  const inToday = of(c.day, "entered"), out = of(c.day, "committed");
  return (
    <>
      <section className="rounded-lg bg-deep p-4 text-white md:px-7 md:py-6">
        <p className="!max-w-none font-display text-[22px] font-extrabold leading-[1.15] md:text-[30px]">{inPortal.length} players are in the portal on {day(dayDate(c.day))}.</p>
        <p className="mt-2 !max-w-none text-[14.5px] text-white/80">Day {c.day} of the invented season: {inToday} entered, {out} found a school.</p>
      </section>
      <div className={`grid items-start gap-4 ${c.day > 2 ? "lg:grid-cols-2" : "lg:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]"}`}>
        {pos[0] ? <Card title="In the portal by position"><Bars rows={pos} /></Card> : null}
        <Card title={c.day > 2 ? "New entries by day" : "The first days"}>
          {c.day > 2 ? <Bars rows={days} /> : <p>A trend needs days. From the third day on, new entries by day stand here.</p>}
          <div className="mt-3"><Act op="day.advance" label="Advance one day" busy="Moving" /></div>
        </Card>
      </div>
    </>
  );
}
