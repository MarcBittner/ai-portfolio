import Link from "@/components/Link";
import { Act } from "@/components/Act";
import { playerHref } from "@/lib/ui";
import type { ListCard } from "./lists";

const n = (x: number) => x.toLocaleString("en-US");

/** With the law signed: the old count, the new count, and in words that nobody was added or dropped by hand. */
function RuleLine({ total, law }: { total: number; law: { before: number; moved: number } }) {
  const more = total - law.before;
  return (
    <div className="rounded-md bg-flagsoft px-3.5 py-3">
      <p className="font-display text-[16px] font-bold leading-snug text-deep">{more ? `${n(law.before)} before, ${n(total)} now` : `Same ${n(total)} players`}</p>
      <p className="mt-0.5 text-[14px]">{more ? `The new clock counts ${n(Math.abs(more))} ${more > 0 ? "more" : "fewer"} with these years left. No player did anything.` : law.moved ? `${n(law.moved)} moved before. By the NCAA's reading, those moves do not count.` : "Nothing on this list depends on the new rules."}</p>
    </div>
  );
}

export function ListGrid({ cards, tourFirst }: { cards: ListCard[]; tourFirst?: boolean }) {
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {cards.map((l, i) => (
        <section key={l.key} className="card flex flex-col gap-3.5" data-tour={tourFirst && i === 0 ? "lists" : undefined}>
          <h3 className="!text-[19px] md:min-h-[2lh]"><Link href={l.href} className="text-deep no-underline hover:underline">{l.name}</Link></h3>
          <div className="flex items-end gap-3">
            <b className="num font-display text-[44px] font-extrabold leading-[.9] text-accent" style={{ fontStretch: "88%" }}>{n(l.total)}</b>
            <p className="text-[14.5px] leading-snug"><span className="block text-muted">{l.total === 1 ? "player" : "players"}</span><span className={l.unseen ? "font-bold text-pine" : ""}>{l.why}</span></p>
          </div>
          {l.law ? <RuleLine total={l.total} law={l.law} /> : null}
          {l.names.length ? (
            <ul className="border-t border-line/70">
              {l.names.map((x) => <li key={x.id} className="rowline py-2"><Link href={playerHref(x.id)} className="font-semibold">{x.name}</Link><span className="muted block">{x.note}</span></li>)}
            </ul>
          ) : null}
          <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1">
            <Link href={l.href} className="btn2 btn-sm">See the whole list</Link>
            {l.id && l.unseen ? <Act op="list.seen" input={{ id: l.id }} label="Mark as seen" className="btn-quiet btn-sm" /> : null}
            {l.id ? <Act op="list.delete" input={{ id: l.id }} label="Delete list" className="btn-quiet btn-sm" /> : null}
          </div>
        </section>
      ))}
    </div>
  );
}
