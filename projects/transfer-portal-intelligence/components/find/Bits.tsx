import Link from "@/components/Link";
import type { ReactNode } from "react";

export const EXAMPLES = {
  football: ["best available left tackle over 300 pounds", "quarterbacks reported for the portal with 2 years left", "cornerbacks from Florida who never moved", "newest wide receivers reported this week"],
  basketball: ["centers over 6'10\" who started this season", "guards with 2 years left who moved once", "high major forwards from Texas", "tallest freshmen centers"],
};

export const SAMPLE_EXAMPLES = {
  football: ["best available left tackle over 300 pounds", "quarterbacks in the portal with 2 years left", "available cornerbacks from Florida", "wide receivers from Texas still uncommitted"],
  basketball: ["best available point guard", "available centers over 6'9\"", "guards with 2 years left", "forwards from Georgia in the portal"],
};

export function SearchBox({ ask, examples }: { ask: string; examples: string[] }) {
  return (
    <div className="card">
      <form action="/coach/search" className="flex flex-col gap-2 md:flex-row">
        <input key={ask} name="ask" defaultValue={ask} maxLength={300} aria-label="Your question" placeholder="Ask the way you'd ask a colleague" className="w-full flex-1 !text-[17px] md:!text-[20px] !py-3" />
        <button className="btn md:px-8">Search</button>
      </form>
      {ask ? null : (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="label">Try</span>
          {examples.map((e) => <Link key={e} href={`/coach/search?ask=${encodeURIComponent(e)}`} className="btn2 btn-sm !whitespace-normal py-1 text-left">{e}</Link>)}
        </div>
      )}
    </div>
  );
}

export function Chips({ items }: { items: { label: string; href: string }[] }) {
  if (!items.length) return null;
  return (
    <ul className="contents" aria-label="Filters in use">
      {items.map((c) => (
        <li key={c.label}><Link href={c.href} scroll={false} className="inline-flex min-h-[34px] items-center gap-2 rounded-full border border-[#b9c5bd] bg-card px-3 text-[14px] font-semibold text-ink no-underline" aria-label={`Remove filter: ${c.label}`}>{c.label}<span aria-hidden="true" className="text-muted">×</span></Link></li>
      ))}
    </ul>
  );
}

export function Select({ name, label, value, options }: { name: string; label: string; value: string; options: [string, string][] }) {
  const all: [string, string][] = !value || options.some(([v]) => v === value) ? options : [[value, value.split(",").join(" or ")], ...options];
  return (
    <label className="field min-w-0">{label}
      <select key={value} name={name} defaultValue={value}>
        <option value="">Any</option>
        {all.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
      </select>
    </label>
  );
}

export function Pager({ page, total, size, href }: { page: number; total: number; size: number; href: (n: number) => string }) {
  const last = Math.max(1, Math.ceil(total / size));
  if (last === 1) return null;
  return (
    <nav className="mt-3 flex flex-wrap items-center gap-3" aria-label="Pages">
      {page > 1 ? <Link className="btn2 btn-sm" href={href(page - 1)}>Previous 25</Link> : null}
      <span className="muted">Page {page} of {last}</span>
      {page < last ? <Link className="btn2 btn-sm" href={href(page + 1)}>Next 25</Link> : null}
    </nav>
  );
}

/** The filters in use, the rest of them behind one press, and saving: one line between the answer and the names. */
export function Tools({ chips, save, children }: { chips: { label: string; href: string }[]; save: ReactNode; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-start gap-2">
      <Chips items={chips} />
      <details className="open:order-last open:w-full">
        <summary className="btn2 btn-sm list-none [&::-webkit-details-marker]:hidden">More filters</summary>
        <div className="card mt-2">{children}</div>
      </details>
      {save}
    </div>
  );
}
