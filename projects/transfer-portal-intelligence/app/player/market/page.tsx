import type { Metadata } from "next";
import { Card, Head, Seg } from "@/components/kit/ui";
import { day } from "@/components/kit/fact";
import { hero, levelIn, LEVEL_NAMES } from "@/lib/me";
import { moveups, searchReal } from "@/lib/real";
import { early } from "@/lib/askreal";
import { REAL_AS_OF } from "@/lib/facts";
import { ctx } from "@/lib/ui";

export const metadata: Metadata = { title: "Players like me" };

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const [c, sp] = await Promise.all([ctx(), searchParams]);
  const h = await hero(c);
  const pos = c.sport === "football" ? h.a.position : "G";
  const group = c.sport === "football" ? "cornerbacks" : "guards";
  const levels: readonly string[] = LEVEL_NAMES[c.sport];
  const from = levels.includes(sp.from ?? "") ? sp.from! : levels[1];
  const [ups, portal] = await Promise.all([moveups(c.sport), searchReal({ sport: c.sport, pos: [pos], status: ["portal"] }, 1)]);
  const rows = levels.map((to) => ups.find((u) => u.pos === pos && u.from_level === from && u.to_level === to)).filter((u) => u != null);
  const PARTS = [["played_more", "Played more", "bg-accent text-white"], ["same", "About the same", "bg-accent/45 text-ink"], ["played_less", "Played less", "bg-flag text-ink"], ["left_again", "Moved again", "bg-[#cfd8d1] text-ink"]] as const;
  const of = (u: (typeof rows)[number]) => { const n = (u.outcomes.counts ?? u.outcomes) as Record<string, number>; return PARTS.map(([k, label, cls]) => ({ k, label, cls, n: n[k] ?? 0, pct: Math.round((100 * (n[k] ?? 0)) / u.n) })); };
  const order = [...rows].sort((x, y) => of(y)[0].pct - of(x)[0].pct), best = order[0], worst = order.at(-1);
  return (
    <div className="stack">
      <Head title="Players like me" lead={`Would I play more somewhere else? What happened to ${group} who changed schools.`} />
      <Card>
        <div className="mb-5 flex flex-wrap items-center gap-3"><span className="label">They left a school in</span><Seg label="Level he left" items={levels.map((l) => ({ href: `/player/market?from=${encodeURIComponent(l)}`, label: l, on: l === from }))} /></div>
        {best ? <p className="!max-w-none font-display text-[24px] font-extrabold leading-tight text-deep md:text-[30px]">Of those who moved to {levelIn(best.to_level)}, {of(best)[0].pct} of 100 played more.{worst && worst !== best ? ` To ${levelIn(worst.to_level)}, it was ${of(worst)[0].pct}.` : ""}</p> : null}
        <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-1.5 text-[13.5px] text-muted">{PARTS.map(([k, label, cls]) => <li key={k} className="inline-flex items-center gap-1.5"><span className={`inline-block h-3 w-3 rounded-[3px] ${cls}`} />{label}</li>)}</ul>
        <ul className="mt-2">
          {rows.map((u) => (
            <li key={u.to_level} className="rowline grid items-center gap-x-6 gap-y-2 py-4 md:grid-cols-[190px_minmax(0,1fr)]">
              <span className="leading-snug"><b className="block font-display text-[17px]">To {levelIn(u.to_level).replace(/ programs$/, "")}</b><span className="text-[13.5px] text-muted">{u.n.toLocaleString("en-US")} players</span></span>
              <span className="flex h-[44px] gap-[2px] overflow-hidden rounded-[6px]" role="img" aria-label={of(u).map((x) => `${x.label} ${x.pct}%`).join(", ")}>
                {of(u).map((x) => x.n ? <span key={x.k} title={`${x.label}: ${x.n} of ${u.n}`} className={`num flex items-center justify-center font-display text-[15px] font-bold ${x.cls}`} style={{ width: `${(100 * x.n) / u.n}%` }}>{x.pct >= 9 ? `${x.pct}%` : ""}</span> : null)}
              </span>
            </li>
          ))}
        </ul>
        <p className="muted mt-3 !max-w-none">{rows[0] ? `${rows[0].years.charAt(0).toUpperCase() + rows[0].years.slice(1)}, real players, public record. ` : ""}This is about a group. It says nothing about you.</p>
      </Card>
      <Card title="Not everyone finds a new school">
        <p><b className="font-display text-[20px]">{c.sport === "football" ? "14" : "28"} of 100</b> {c.sport === "football" ? "top-level football players" : "Division I basketball players"} who entered in 2025-26 have no new school on record.{portal.total ? ` ${portal.total.toLocaleString("en-US")} ${group} are ${early(c.sport) ? "reported for the portal" : "in the portal now"}.` : ""}</p>
        <p className="muted mt-1.5 !max-w-none">NCAA transfer portal dashboard, data to Dec 18, 2026, and the public record of {day(REAL_AS_OF)}. No school on record can also mean that nobody reported it.</p>
      </Card>
    </div>
  );
}
