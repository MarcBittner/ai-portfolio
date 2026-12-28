import type React from "react";
import Link from "@/components/Link";
import { compare, whyRefused, type Match, type ReviewItem } from "@/lib/review";
import { playerHref } from "@/lib/ui";
import { Act } from "../Act";
import { AskReview } from "./AskReview";

const MATCH: Record<Match, [string, string]> = { agrees: ["Agrees", "text-pine"], close: ["Close", "text-warn"], differs: ["Differs", "text-bad"], unlisted: ["Nothing to compare", "text-muted"] };

export const listed = (item: ReviewItem) => `${String(item.fields.first)} ${String(item.fields.last)}`;
export const candName = (item: ReviewItem, id: string | null) => {
  const c = item.candidates.find((x) => x.athlete_id === id)?.card;
  return c ? `${c.first} ${c.last}` : "a player";
};

export function Decided({ item, day }: { item: ReviewItem; day: number | null }) {
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-lg bg-accentsoft px-3.5 py-3">
      <div className="min-w-0"><b>Decided by you, and logged{day == null ? "" : `, day ${day}`}</b><div className="text-[14.5px]">{item.verdict === "merge" ? `The listing is ${candName(item, item.decided_athlete)}.` : "The listing is neither of the players offered."}</div></div>
      <Act url="/api/review" body={{ action: "undo", record_id: item.record_id }} label="Undo" />
    </div>
  );
}

/** One refused listing: what the school wrote beside each player it could be. */
export function Case({ item, day, tour = false }: { item: ReviewItem; day: number | null; tour?: boolean }) {
  const rows = compare(item), n = item.candidates.length;
  const names = Object.fromEntries(item.candidates.map((c) => [c.athlete_id, candName(item, c.athlete_id)]));
  const cols = n === 1 ? "md:grid-cols-[150px_repeat(2,minmax(0,1fr))]" : n === 2 ? "md:grid-cols-[150px_repeat(3,minmax(0,1fr))]" : "md:grid-cols-[120px_repeat(4,minmax(0,1fr))]";
  const phone = { "--n": n + 1 } as React.CSSProperties;
  const grid = `grid grid-cols-[repeat(var(--n),minmax(0,1fr))] ${cols}`;
  const cell = "min-w-0 break-words px-1.5 md:px-3";
  const differs = rows.filter((r) => r.cells.some((c) => c.match !== "agrees") && ["Class", "Height", "School before"].includes(r.label)).map((r) => r.label.toLowerCase());
  const lookup = `His full first name on the school's own roster page${differs.length ? `, and his ${differs.join(" and ")}` : ""}.`;
  const speaks = item.candidates.map((c, i) => {
    const off = rows.slice(1).filter((r) => r.cells[i].match === "close" || r.cells[i].match === "differs").map((r) => r.label.toLowerCase());
    return `${names[c.athlete_id]}: ${off.length ? `${off.join(" and ")} ${off.length > 1 ? "do" : "does"} not quite fit` : "everything else listed agrees"}.`;
  });
  return (
    <div className="flex flex-col gap-4">
      <div>
        <div className={`${grid} items-end border-b-2 border-line pb-2`} style={phone}>
          <span className="hidden md:block" />
          <div className={cell}><span className="label block">The roster says</span><b className="font-display text-[18px] leading-tight md:text-[21px]">{listed(item)}</b></div>
          {item.candidates.map((c) => (
            <div key={c.athlete_id} className={cell}><span className="label block">In the portal</span><Link href={playerHref(c.athlete_id)} className="font-display text-[18px] font-bold leading-tight md:text-[21px]">{names[c.athlete_id]}</Link></div>
          ))}
        </div>
        {rows.map((r) => {
          const split = r.cells.some((c) => c.match === "differs" || (c.match === "close" && r.label !== "First name"));
          return (
            <div key={r.label} className={`rowline py-1.5 md:py-[7px] ${split ? "bg-flagsoft" : ""}`}>
              <div className="label px-1.5 md:hidden">{r.label}</div>
              <div className={`${grid} items-baseline`} style={phone}>
                <span className={`label hidden md:block md:pl-3 ${split ? "!text-ink" : ""}`}>{r.label}</span>
                <div className={`${cell} font-semibold`}>{r.listing}</div>
                {r.cells.map((c, i) => (
                  <div key={i} className={`${cell} md:flex md:flex-wrap md:items-baseline md:gap-x-2.5`}><span>{c.value}</span><span className={`block text-[13px] font-semibold ${MATCH[c.match][1]}`}>{r.label === "First name" && c.match === "close" && /^\w\.?$/.test(r.listing) ? "Initial fits" : MATCH[c.match][0]}</span></div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      <div className="rounded-lg bg-soft px-3.5 py-3">
        <h3 className="mb-1">Why the rules will not link it</h3>
        <ul className="list-disc pl-4 text-[14.5px]">{whyRefused(item).map((w) => <li key={w}>{w}</li>)}</ul>
      </div>
      {item.verdict ? <div data-tour={tour ? "review-decide" : undefined}><Decided item={item} day={day} /></div> : (
        <>
          <AskReview recordId={item.record_id} names={names} lookup={lookup} speaks={speaks} tour={tour ? "review-ask" : undefined} />
          <div className={`${grid} items-start gap-y-2 border-t-2 border-line pt-3`} style={phone} data-tour={tour ? "review-decide" : undefined}>
            <span className="hidden font-display text-[15.5px] font-bold leading-[34px] text-deep md:block md:pl-3">You decide</span>
            <div className={cell}><Act url="/api/review" body={{ action: "reject", record_id: item.record_id }} label={n === 2 ? "Neither" : n === 1 ? "Not him" : "None of these"} /></div>
            {item.candidates.map((c) => (
              <div key={c.athlete_id} className={cell}><Act url="/api/review" body={{ action: "approve", record_id: item.record_id, athlete_id: c.athlete_id }} label="This is him" /><span className="muted block md:hidden">{names[c.athlete_id]}</span></div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
