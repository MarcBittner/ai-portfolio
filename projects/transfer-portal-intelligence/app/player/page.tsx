import type { Metadata } from "next";
import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { Card, Head, SampleTag } from "@/components/kit/ui";
import { FactGrid, Rows } from "@/components/me/bits";
import { WrongFact } from "@/components/player/parts";
import { fixes, hero, lookers, on, publicRows, viewOf } from "@/lib/me";
import { ctx, playerHref } from "@/lib/ui";

export const metadata: Metadata = { title: "My page" };

export default async function Page() {
  const c = await ctx(), h = await hero(c), { a, me, id, name } = h;
  const facts = publicRows(a, h.flags);
  const extra = viewOf("other", a, me, h.claim, h.flags).filter((r) => r.value != null && !facts.some((f) => f.key === r.key) && r.key !== "claimed");
  const weight = facts.find((r) => r.key === "weight")!;
  const report = h.flags.find((f) => f.athleteId === id && f.field === "Weight");
  const next = !me.claimed ? null
    : !me.story.coach ? { text: "Write two sentences on what a coach should know. Film shows how you play, not how you work.", href: "/player/film#story", button: "Write them" }
    : !me.film.some((f) => f.url) ? { text: "Add your best recent clip and put it first.", href: "/player/film", button: "Add a clip" }
    : h.claim && !h.claim.answer ? { text: `${h.claim.agency} says it represents you. Answer yes or no.`, href: "/player/agent", button: "Answer" }
    : null;
  const told = lookers(id, c.sport, report?.answeredDay ?? c.day).reduce((n, l) => n + l.looked, 0);
  return (
    <div className="stack">
      <Head title={me.claimed ? "Your page" : "Your page exists already"} lead={me.claimed ? "This is what coaches see now. Is every fact right?" : "It was built from the public record, and coaches can read it now. Claim it and fix what is wrong."} />
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,.85fr)]">
        <section className="card !p-0" data-tour="me-page">
          <div className="h-2 rounded-t-lg bg-deep" />
          <div className="flex flex-wrap items-center gap-x-4 gap-y-3 p-4 md:p-6">
            <span className="flex h-[66px] w-[66px] items-center justify-center rounded-lg bg-accent font-display text-[26px] font-extrabold text-white">{a.position}</span>
            <div className="min-w-0 flex-1 basis-[200px]"><h2 className="!text-[28px]">{name}</h2><p className="mt-0.5 text-[15.5px] text-muted">{a.cur_name}, {facts[1].value}</p></div>
            <SampleTag />
          </div>
          <div className="mx-4 mb-5 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg bg-moss px-4 py-3 md:mx-6">
            {me.claimed ? <><b className="text-pine">Claimed on {on(me.claimedDay ?? 1)}</b><span className="text-[14.5px]">Your school still sees the page it saw before.</span></>
              : <><Act op="me.claim" label="Claim your page" className="btn" /><span className="text-[14.5px]">One step, in any browser. Your school is not told.</span></>}
          </div>
          <div className="px-4 md:px-6"><FactGrid rows={facts} on={on(c.day)} /></div>
          {extra.length ? <div className="mx-4 mt-3 border-t border-line md:mx-6"><Rows rows={extra} /></div> : null}
          <p className="px-4 pb-5 pt-4 md:px-6"><Link className="btn2" href={playerHref(id)}>See it as a coach</Link></p>
        </section>
        <div className="stack">
          {next ? <Card title="What would help most now"><p className="text-[15px]">{next.text}</p><Link className="btn2 mt-3" href={next.href}>{next.button}</Link></Card> : null}
          <Card title={report?.status === "open" ? "Your report about your weight" : report?.status === "fixed" ? "Your weight is fixed" : "Is your weight out of date?"} tour="me-fix">
            {!report ? <p className="mb-3 text-[15px]">Your page says <b>{weight.value}</b>, from a roster. If you have weighed in since, say so.</p> : null}
            {report ? (
              <ol className="flex flex-col">
                {[
                  { t: "Sent", d: `${on(report.day)}: ${report.from}, you say ${/^\d+$/.test(report.to) ? `${report.to} lb` : report.to}`, done: true },
                  { t: "Checked by a person", d: report.answeredDay ? `${on(report.answeredDay)}. ${report.answer}` : "Waiting. A person asks the school.", done: !!report.answeredDay },
                  report.status === "kept" ? { t: "Not changed", d: `Your page keeps ${report.from}.`, done: true } : { t: "Fixed", d: report.status === "fixed" ? `Your page reads ${fixes(h.flags, id).weight?.to}, with your mark beside it.` : "Not yet", done: report.status === "fixed" },
                  { t: "Everyone who saw the old value was told", d: report.status === "fixed" ? `${told} programs that looked at your page that week.` : "After the fix", done: report.status === "fixed" },
                ].map((s) => (
                  <li key={s.t} className={`relative border-l-2 pb-3.5 pl-4 last:pb-0 ${s.done ? "border-pine" : "border-line"}`}>
                    <span className={`absolute -left-[7px] top-[5px] h-3 w-3 rounded-full ${s.done ? "bg-pine" : "border-2 border-line bg-card"}`} />
                    <b className={s.done ? "" : "text-muted"}>{s.t}</b><p className="muted">{s.d}</p>
                  </li>
                ))}
              </ol>
            ) : null}
            {report?.status === "open" ? (
              <div className="mt-4 flex flex-wrap items-center gap-3"><Act op="day.advance" label="Advance one day" className="btn" /><Link className="btn2" href="/coach/review#facts">Answer it as the data desk</Link></div>
            ) : (
              <div className={report ? "mt-3" : ""}><WrongFact key={`${c.sport}${report?.id ?? ""}`} id={id} name={name} by="player" start={!report} fields={[{ field: "Weight", now: weight.value! }, ...facts.filter((r) => ["height", "position", "class", "home_town"].includes(r.key)).map((r) => ({ field: r.label, now: r.value! }))]} /></div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
