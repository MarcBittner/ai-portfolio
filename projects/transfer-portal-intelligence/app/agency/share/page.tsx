import Link from "@/components/Link";
import { CopyLink } from "@/components/agency/CopyLink";
import { SharedList } from "@/components/agency/SharedList";
import { shareData, type ShareParams } from "@/components/agency/shareData";
import { Card, Head, Pos, SampleTag } from "@/components/kit/ui";
import { confirmed, fullName, STATE_TEXT } from "@/lib/agency";
import { ctx } from "@/lib/ui";

export default async function Page({ searchParams }: { searchParams: Promise<ShareParams> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  const d = await shareData(c, sp);
  return (
    <div className="stack">
      <Head title="Client list to send" lead="What will a program see when you send it your clients?"><SampleTag /></Head>
      <div className="grid items-start gap-4 lg:grid-cols-[340px_minmax(0,1fr)]">
        <Card title="Your choice">
          <form key={d.path} action="/agency/share" className="flex flex-col gap-3">
            <input type="hidden" name="made" value="1" />
            <fieldset className="flex flex-col">
              <legend className="label mb-1">Clients on the list</legend>
              {d.all.map(({ a, state }) => {
                const can = confirmed(state);
                return (
                  <label key={a.id} className={`rowline flex min-h-[44px] items-center gap-2.5 py-1.5 ${can ? "cursor-pointer" : "text-muted"}`}>
                    <input type="checkbox" name="id" value={a.id} disabled={!can} defaultChecked={d.chosen.some((x) => x.a.id === a.id)} className="h-[18px] w-[18px] shrink-0 accent-[#0f5b3e]" />
                    <Pos p={a.position} />
                    <span className="min-w-0"><span className="block text-[14.5px] font-semibold">{fullName(a)}</span>{can && state !== "stale" ? null : <span className="block text-[12.5px]">{can ? "Old confirmation, ask him again" : `Cannot be sent: ${STATE_TEXT[state].toLowerCase()}`}</span>}</span>
                  </label>
                );
              })}
            </fieldset>
            <label className="field">Title<input name="t" defaultValue={d.title} maxLength={80} /></label>
            <label className="field">Note<textarea name="n" rows={3} defaultValue={d.note} maxLength={400} /></label>
            <button type="submit" className="btn2">Update the preview</button>
          </form>
        </Card>
        <section className="flex min-w-0 flex-col gap-3" aria-label="Preview">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2>As the program opens it</h2>
            <div className="flex flex-wrap items-center gap-2"><CopyLink path={d.path} /><Link className="btn2" href={d.path}>Open it</Link></div>
          </div>
          <SharedList title={d.title} note={d.note} rows={d.chosen} today={c.day} />
        </section>
      </div>
    </div>
  );
}
