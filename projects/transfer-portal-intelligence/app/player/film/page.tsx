import type { Metadata } from "next";
import { Act } from "@/components/Act";
import { Card, Head, SampleTag } from "@/components/kit/ui";
import { AddClip, Story } from "@/components/me/forms";
import { hero } from "@/lib/me";
import { ctx } from "@/lib/ui";

export const metadata: Metadata = { title: "Film and story" };

export default async function Page() {
  const c = await ctx(), h = await hero(c), { me } = h;
  const shown = me.film.filter((f) => f.shown);
  let n = 0;
  return (
    <div className="stack">
      <Head title="Film and story" lead="What does a coach watch first, and what does he hear from me?"><SampleTag /></Head>
      {!me.claimed ? <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg bg-flagsoft px-4 py-3"><Act op="me.claim" label="Claim your page" className="btn" /><span>Coaches get your film and your words once you claim your page.</span></div> : null}
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card title="Film" aside="in the order a coach sees it">
          <ol className="flex flex-col">
            {me.film.map((f, i) => (
              <li key={`${i}${f.title}`} className="rowline flex flex-wrap items-center gap-x-3.5 gap-y-2 py-3">
                <span aria-hidden className={`flex h-[52px] w-[84px] shrink-0 items-center justify-center rounded-md ${f.shown ? "bg-deep text-white" : "border border-dashed border-[#b9c5bd] bg-soft text-unknown"}`}>{f.shown ? <svg width="22" height="22" viewBox="0 0 22 22"><path d="M6 3.5v15l12.5-7.5z" fill="currentColor" /></svg> : <span className="text-[13px] font-semibold">Hidden</span>}</span>
                <div className="min-w-0 flex-1 basis-[120px]">
                  <b className={`block leading-snug ${f.shown ? "" : "text-muted"}`}>{f.url ? <a href={f.url} rel="noreferrer noopener" target="_blank">{f.title}</a> : f.title}</b>
                  <span className="text-[13.5px] text-muted">{f.shown ? (++n === 1 ? "Plays first" : `Plays number ${n}`) : `${f.season} season`}</span>
                </div>
                <div className="flex gap-2">
                  {i > 0 && f.shown && f !== shown[0] ? <Act op="me.film.up" input={{ i }} label="Move up" className="btn2 btn-sm" /> : null}
                  <Act op="me.film.shown" input={{ i, shown: !f.shown }} label={f.shown ? "Hide" : "Show"} className="btn2 btn-sm" />
                </div>
              </li>
            ))}
          </ol>
          <details className="mt-3 rounded-lg bg-soft p-3.5"><summary className="cursor-pointer font-semibold">Add a clip by link</summary><div className="mt-3"><AddClip /></div></details>
        </Card>
        <Card title="Your story" id="story"><Story key={c.sport} story={me.story} claimed={me.claimed} entered={me.entered} /></Card>
      </div>
    </div>
  );
}
