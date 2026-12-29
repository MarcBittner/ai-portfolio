import Link from "@/components/Link";
import { ListGrid } from "@/components/find/ListGrid";
import { realLists, sampleLists } from "@/components/find/lists";
import { Act } from "@/components/Act";
import { Badge, Head } from "@/components/kit/ui";
import { early } from "@/lib/askreal";
import { REPORTED } from "@/lib/law";
import { ctx } from "@/lib/ui";

const CHANGED = [
  ["Transfers", "One move is free, and a move made in 2026-27 uses it. Earlier moves do not count, by the NCAA's reading, so \"Moved twice\" stays and his free transfer reads \"Not used\"."],
  ["Years left", "Five calendar years from his first season on a roster, no longer his class. The clock starts earlier if he turned 19 before the year he enrolled."],
] as const;

export default async function Page() {
  const c = await ctx();
  const real = c.world === "real", signed = real && c.law === "signed";
  const { saved, ready } = real ? await realLists(c) : await sampleLists(c);
  const lists = (
    <>
      {saved.length ? <><h2>Your lists</h2><ListGrid cards={saved} tourFirst={!signed} /></> : null}
      {saved.length ? <h2 className="mt-2">Ready-made lists</h2> : null}
      <ListGrid cards={ready} tourFirst={!signed && !saved.length} />
    </>
  );
  return (
    <div className="stack">
      <Head title="Smart lists" lead={real ? "What changed in the searches you keep?" : `What changed in the searches you keep? Day ${c.day} of the invented season.`}>
        {real ? null : <Badge kind="sample">Invented players</Badge>}
        <Link href="/coach/search" className="btn">New list from a search</Link>
      </Head>
      {signed ? (
        <div className="stack" data-tour="lists">
          <section className="rounded-lg bg-deep p-4 text-white md:p-6">
            <h2 className="!text-[24px] !text-white md:!text-[30px]">The rule changed. The players did not.</h2>
            <dl className="mt-3 grid gap-x-8 gap-y-2 md:grid-cols-2">
              {CHANGED.map(([k, v]) => <div key={k}><dt className="font-display font-bold text-flag">{k}</dt><dd className="text-[14.5px] text-white/85">{v}</dd></div>)}
            </dl>
          </section>
          {lists}
        </div>
      ) : lists}
      {!real ? (
        <div className="flex flex-wrap items-center gap-3 rounded-lg bg-soft px-4 py-3 text-[14.5px]"><span className="flex-1 basis-[260px]">These lists move with the invented season: who joined and who left shows on the card.</span><Act op="day.advance" label="Advance one day" busy="Moving" /></div>
      ) : null}
      <p className="muted !max-w-none">{saved.length ? "" : "To keep your own list, search for what you need and press \"Save as a smart list\". "}{real && early(c.sport) ? REPORTED.note : ""}</p>
    </div>
  );
}
