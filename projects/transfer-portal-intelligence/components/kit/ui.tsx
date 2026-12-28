import Link from "@/components/Link";
import type { ReactNode } from "react";

/** Top of every screen: what it answers, in one line, and the one or two things to do. */
export function Head({ title, lead, children }: { title: ReactNode; lead?: ReactNode; children?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0"><h1>{title}</h1>{lead ? <p className="lead">{lead}</p> : null}</div>
      {children ? <div className="flex flex-wrap items-center gap-2">{children}</div> : null}
    </header>
  );
}
export function Card({ title, aside, children, className = "", tour, id }: { title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string; tour?: string; id?: string }) {
  return (
    <section className={`card ${className}`} data-tour={tour} id={id}>
      {title || aside ? <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">{title ? <h2>{title}</h2> : <span />}{aside ? <div className="muted">{aside}</div> : null}</div> : null}
      {children}
    </section>
  );
}
export function Badge({ kind = "", children }: { kind?: "" | "portal" | "committed" | "rostered" | "hold" | "sample" | "calc"; children: ReactNode }) {
  return <span className={`badge ${{ "": "", portal: "b-portal", committed: "b-committed", rostered: "b-rostered", hold: "b-hold", sample: "b-sample", calc: "b-calc" }[kind]}`}>{children}</span>;
}
export const SampleTag = () => <Badge kind="sample">Invented player</Badge>;
export const Pos = ({ p }: { p: string }) => <span className="pos">{p}</span>;
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="rounded-lg border border-dashed border-[#b9c5bd] bg-soft px-5 py-8 text-center"><h3>{title}</h3>{children ? <div className="mx-auto mt-1.5 max-w-[56ch] text-[14.5px] text-muted">{children}</div> : null}</div>;
}
/** A choice kept in the address, so a view can be sent to somebody. */
export function Seg({ items, label }: { items: { href: string; label: ReactNode; on: boolean }[]; label: string }) {
  return <nav className="seg max-w-full overflow-x-auto" aria-label={label}>{items.map((i) => <Link key={i.href} href={i.href} aria-current={i.on ? "true" : undefined} scroll={false}>{i.label}</Link>)}</nav>;
}
/** Something worked out, not a fact: other colour, dashed edge, the reasons beside it. */
export function Guess({ title, children }: { title?: ReactNode; children: ReactNode }) {
  return <div className="guess">{title ? <h3 className="mb-1.5 text-calc">{title}</h3> : null}{children}</div>;
}
/** One horizontal bar per row; the number is always written out. */
export function Bars({ rows, max, unit = "", tone = "bg-accent" }: { rows: { label: ReactNode; value: number; note?: ReactNode; href?: string }[]; max?: number; unit?: string; tone?: string }) {
  const m = max ?? Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul className="flex flex-col gap-2">
      {rows.map((r, i) => (
        <li key={i} className="grid grid-cols-[minmax(96px,34%)_1fr_auto] items-center gap-3 text-[14.5px]">
          <span className="font-medium leading-tight">{r.href ? <Link href={r.href}>{r.label}</Link> : r.label}</span>
          <span className="h-[14px] rounded-r-[4px] bg-soft"><span className={`block h-full rounded-r-[4px] ${tone}`} style={{ width: `${Math.max(1, (100 * r.value) / m)}%` }} /></span>
          <span className="num font-semibold">{r.value.toLocaleString("en-US")}{unit}{r.note ? <span className="ml-2 font-normal text-muted">{r.note}</span> : null}</span>
        </li>
      ))}
    </ul>
  );
}
