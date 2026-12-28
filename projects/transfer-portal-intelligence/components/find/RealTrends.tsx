import { SRC } from "@/components/kit/fact";
import { Bars, Card } from "@/components/kit/ui";
import { day, early, posName } from "@/lib/askreal";
import { REPORTED } from "@/lib/law";
import { insights, LEVELS } from "@/lib/real";
import type { Ctx } from "@/lib/ui";
import { Net } from "./Net";

const n = (x: number) => x.toLocaleString("en-US");
const cap = (s: string) => s.replace(/^./, (c) => c.toUpperCase());
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function Source({ src, asOf, note }: { src: string; asOf: string; note?: string }) {
  return <p className="muted mt-3">{note ? `${note} ` : ""}Source: {SRC[src]?.label ?? src}, {day(asOf)}.</p>;
}
const Say = ({ children }: { children: React.ReactNode }) => <p className="mb-3 text-[16px] font-semibold">{children}</p>;

export async function RealTrends({ c }: { c: Ctx }) {
  const all = await insights(c.sport);
  const football = c.sport === "football";
  const reports = early(c.sport), word = reports ? "reports" : "entries";
  const byDay = all.entries_by_day, byPos = all.by_pos, conf = all.by_conf_net, flow = all.flow_levels;

  let time: { label: string; value: number; note?: string }[] = [];
  let timeSay = "";
  if (byDay && football) {
    const every = (byDay.data as { this: { date: string; n: number }[] }).this;
    // The day we looked is not over; the weeks end on the last day with a report, as on Today.
    const rows = every.slice(0, every.reduce((at, x, i) => (x.n > 0 ? i + 1 : at), 0));
    for (let end = rows.length; end > 0 && time.length < 8; end -= 7) {
      const week = rows.slice(Math.max(0, end - 7), end);
      time.unshift({ label: `Week to ${day(week[week.length - 1].date).replace(/, \d{4}/, "")}`, value: week.reduce((s, x) => s + x.n, 0) });
    }
  } else if (byDay) {
    const d = byDay.data as { days: { day: string; this_new: number; last_new: number }[]; cycle: number; last_cycle: number };
    const by = new Map<number, [number, number]>();
    for (const x of d.days) {
      const m = Number(x.day.slice(0, 2)) - 1, v = by.get(m) ?? [0, 0];
      by.set(m, [v[0] + x.this_new, v[1] + x.last_new]);
    }
    time = [...by].map(([m, [now, last]]) => ({ label: MONTHS[m], value: now, note: `${d.last_cycle}: ${n(last)}` }));
    const top = time.reduce((a, b) => (b.value > a.value ? b : a), time[0]);
    if (top) timeSay = `Most spring ${d.cycle} entries came in ${top.label}: ${n(top.value)}.`;
  }
  const posData = byPos?.data as { rows: { pos: string; this: number; last?: number; last_total?: number }[]; note?: string; last_cycle?: number } | undefined;
  const pos = [...(posData?.rows ?? [])].filter((r) => r.pos !== "ATH").sort((a, b) => b.this - a.this);
  const posLabel = (p: string) => cap(({ PG: "point guards", SG: "shooting guards", CG: "combo guards", SF: "small forwards", PF: "power forwards" } as Record<string, string>)[p] ?? posName(p));
  const confData = conf?.data as { rows: { conference: string; in: number; out: number; net: number }[]; note?: string } | undefined;
  const nets = [...(confData?.rows ?? [])].sort((a, b) => b.net - a.net);
  const flows = ((flow?.data as { rows: { from: string; to: string; n: number }[] } | undefined)?.rows ?? []);
  const max = Math.max(1, ...flows.map((f) => f.n));
  const levels = LEVELS[c.sport];
  const up = flows.filter((f) => levels.includes(f.from) && levels.includes(f.to) && levels.indexOf(f.to) < levels.indexOf(f.from)).reduce((s, f) => s + f.n, 0);
  const down = flows.filter((f) => levels.includes(f.from) && levels.includes(f.to) && levels.indexOf(f.to) > levels.indexOf(f.from)).reduce((s, f) => s + f.n, 0);

  const lead = football
    ? time.length ? `${n(time[time.length - 1].value)} ${word} in the last 7 days. ${posLabel(pos[0]?.pos ?? "")} are the largest group this cycle.` : ""
    : timeSay;
  const few = nets.length > 8 ? [...nets.slice(0, 4), ...nets.slice(-4)] : nets;
  const line = (r: (typeof nets)[number]) => ({ ...r, label: r.conference });
  return (
    <>
      <section className="rounded-lg bg-deep p-4 text-white md:px-7 md:py-6">
        <p className="!max-w-none font-display text-[22px] font-extrabold leading-[1.15] md:text-[30px]">{lead}</p>
        <p className="mt-2 !max-w-none text-[14.5px] text-white/80">{n(up)} players moved up a level in the last full cycle, {n(down)} moved down.{reports ? ` ${REPORTED.note}` : ""}</p>
      </section>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        {byDay ? (
          <Card title={football ? `${cap(word)} by week` : "Entries by month, spring window"}>
            <Bars rows={time} />
            <Source src={byDay.src} asOf={byDay.as_of} />
          </Card>
        ) : null}
        {pos[0] ? (
          <Card title={`${cap(word)} by position`}>
            <Bars rows={pos.slice(0, 9).map((r) => ({ label: posLabel(r.pos), value: r.this, note: r.last != null ? `${posData!.last_cycle}: ${n(r.last)}` : undefined }))} />
            {c.sport === "football" ? <p className="muted mt-2 !max-w-none">Positions as the portal list names them. Search goes by the roster, so its cornerbacks and safeties are counted differently.</p> : null}
            <Source src={byPos.src} asOf={byPos.as_of} />
          </Card>
        ) : null}
        {flows.length ? (
          <Card title="Where they went, last full cycle">
            <div className="flex flex-col gap-4">
              {levels.map((from) => (
                <div key={from}>
                  <h3 className="mb-1.5">Left {from === "FCS" ? "an" : "a"} {/major/.test(from) ? from.toLowerCase() : from} school</h3>
                  <Bars max={max} rows={flows.filter((f) => f.from === from && f.to !== "Other").sort((a, b) => b.n - a.n).map((f) => ({ label: f.to === "No school recorded" ? "No new school" : `To ${f.to}`, value: f.n }))} />
                </div>
              ))}
            </div>
            <Source src={flow.src} asOf={flow.as_of} />
          </Card>
        ) : null}
        {nets.length ? (
          <Card title="Gained and lost by conference, last full cycle">
            <Say>{nets[0].conference} gained the most. {nets[nets.length - 1].conference} lost the most.</Say>
            <Net rows={few.map(line)} />
            {few.length < nets.length ? <details><summary className="btn2 btn-sm mt-3 inline-flex cursor-pointer list-none">Show all {nets.length} conferences</summary><div className="mt-3"><Net rows={nets.map(line)} /></div></details> : null}
            <Source src={conf.src} asOf={conf.as_of} note={confData?.note} />
          </Card>
        ) : null}
      </div>
    </>
  );
}
