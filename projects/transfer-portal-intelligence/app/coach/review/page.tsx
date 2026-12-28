import Link from "@/components/Link";
import { Case, Decided, listed } from "@/components/study/Case";
import { Act } from "@/components/Act";
import { Badge, Card, Empty, Head, SampleTag } from "@/components/kit/ui";
import { accuracy, reviewQueue } from "@/lib/review";
import { logs, read, type Flag } from "@/lib/store";
import { ctx, isReal, playerHref } from "@/lib/ui";

export const metadata = { title: "Destinations review" };
const share = (n: number, d: number) => (d ? `${Math.round((100 * n) / d)}%` : "none yet");

export default async function Page() {
  const c = await ctx();
  // The queue holds a third sport to test the matching rules. This product is for two, so its cases stay out of sight.
  const [all, acc, flags] = await Promise.all([reviewQueue(c.vid, c.day), accuracy(c.vid, c.day), read("flags")]);
  const items = all.filter((i) => i.fields.sport !== "Baseball");
  const log = (await logs(60)).filter((l) => l.kind === "review");
  const dayOf = (id: string) => log.find((l) => l.ref === id)?.day ?? null;
  const first = items.find((i) => i.fields.last === "Raslow" && i.fields.first === "M.") ?? items.find((i) => !i.verdict) ?? items[0];
  const rest = items.filter((i) => !i.verdict && i !== first);
  const done = items.filter((i) => i.verdict && i !== first);
  const made = acc.rule_links + acc.appr_links, right = acc.rule_correct + acc.appr_correct;
  return (
    <div className="stack">
      <Head title="Destinations review" lead="A school lists a new transfer. Which player in the portal is he?"><SampleTag /></Head>
      {first ? (
        <Card title={`${listed(first)} is on the new ${first.dest_name} roster`} aside={`Listed day ${first.day}`} tour="review-first">
          <Case item={first} day={dayOf(first.record_id)} tour />
        </Card>
      ) : <Empty title="Nothing is waiting">New roster listings arrive as days pass. Press Advance one day.</Empty>}
      {rest.length ? (
        <Card title={`${rest.length} more to check`}>
          <ul>
            {rest.slice(0, 15).map((i) => (
              <li key={i.record_id} className="rowline">
                <details>
                  <summary className="flex min-h-[44px] cursor-pointer items-center justify-between gap-x-4 py-2"><span><b>{listed(i)}</b> <span className="muted">{[String(i.fields.sport), i.fields.position].filter(Boolean).join(", ")}. New at {i.dest_name}</span></span><span className="btn-quiet">Check</span></summary>
                  <div className="pb-4 pt-2"><Case item={i} day={null} /></div>
                </details>
              </li>
            ))}
          </ul>
          {rest.length > 15 ? <p className="muted mt-2">{rest.length - 15} older ones follow as you decide these.</p> : null}
        </Card>
      ) : null}
      {done.length || log.length ? (
        <Card title="Log">
          {done.length ? <ul className="mb-3 flex flex-col gap-2">{done.map((i) => <li key={i.record_id}><div className="mb-1"><b>{listed(i)}</b> <span className="muted">on the {i.dest_name} roster</span></div><Decided item={i} day={dayOf(i.record_id)} /></li>)}</ul> : null}
          <ul>{log.slice(0, 6).map((l) => <li key={l.id} className="rowline py-1.5 text-[14.5px]"><span className="muted">Day {l.day}.</span> {l.text}</li>)}</ul>
        </Card>
      ) : null}
      <FactReports items={flags.items} />
      <Card title="How well the matching does">
        <p className="!max-w-none">The rules made {acc.rule_links} links by themselves, and {acc.rule_correct === acc.rule_links ? "all of them point" : `${acc.rule_correct} of them point`} at the right player. They found {acc.rule_correct} of the {acc.should_link} arrivals who have a portal record. The rest wait for a person: a gap can be filled, a wrong link spreads.</p>
        {acc.appr_links ? <p className="mt-1.5 !max-w-none">With your decisions: {right} of {made} links are right, and {right} of {acc.should_link} arrivals are found.</p> : null}
        <p className="muted mt-1.5">Checked against an answer key that neither the rules nor the AI can see. Precision {share(right, made)}, recall {share(right, acc.should_link)}.</p>
      </Card>
    </div>
  );
}

function FactReports({ items }: { items: Flag[] }) {
  const sorted = [...items].sort((a, b) => Number(b.status === "open") - Number(a.status === "open"));
  const groups = [{ real: false, title: "Invented players", list: sorted.filter((f) => !isReal(f.athleteId)) }, { real: true, title: "Real players, public facts", list: sorted.filter((f) => isReal(f.athleteId)) }].filter((g) => g.list.length);
  return (
    <Card title="Facts reported as wrong" id="facts" aside={items.length ? `${items.filter((f) => f.status === "open").length} open` : undefined}>
      {groups.length ? groups.map((g) => (
        <div key={g.title} className="mb-3 last:mb-0">
          <h3 className="mb-1">{g.title}</h3>
          <ul>
            {g.list.map((f) => (
              <li key={f.id} className="rowline flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <Link href={playerHref(f.athleteId)} className="font-bold">{f.name}</Link> <span className="muted">{f.by === "player" ? "Reported by the player" : "Reported by a coach"}, day {f.day}</span>
                  <div>{f.field}: now <b>{f.from || "unknown"}</b>, reported as <b>{f.to}</b></div>
                </div>
                {f.status === "open" ? (
                  <div className="flex gap-2"><Act op="flag.answer" input={{ flag: f.id, verdict: "fix" }} label="Fix it" className="btn btn-sm" /><Act op="flag.answer" input={{ flag: f.id, verdict: "keep" }} label="Keep it" /></div>
                ) : (
                  <div className="max-w-[360px]"><Badge kind="committed">{f.status === "fixed" ? "Fixed" : "Kept"}, day {f.answeredDay}</Badge><div className="muted">{f.answer}</div></div>
                )}
              </li>
            ))}
          </ul>
        </div>
      )) : <p>Nothing is waiting. When a player or a coach presses &quot;Wrong fact?&quot; on a page, it lands here for a person to answer. <Link href="/coach/search">Open a player</Link></p>}
    </Card>
  );
}
