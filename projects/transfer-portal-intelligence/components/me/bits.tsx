import { Mark, BY_TEXT } from "@/components/kit/fact";
import type { Row } from "@/lib/me";

/** Facts as a viewer gets them: label, value, and under it who says so. */
export function Rows({ rows, changed = [], empty = "Not shown" }: { rows: Row[]; changed?: string[]; empty?: string }) {
  return (
    <dl className="flex flex-col">
      {rows.map((r) => (
        <div key={r.key} className={`grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-b border-line/70 py-2 last:border-b-0 ${changed.includes(r.key) ? "-mx-2 rounded-md bg-flagsoft px-2" : ""}`}>
          <dt className="min-w-0">
            <span className="block text-[14.5px] font-semibold">{r.label}</span>
            {r.value != null ? <span className="flex items-start gap-1.5 text-[13px] leading-snug text-muted"><span className="mt-[1px]"><Mark by={r.by} size={13} /></span><span>{r.who ?? BY_TEXT[r.by]}</span></span> : null}
          </dt>
          <dd className={`max-w-[200px] text-right leading-tight ${r.value == null ? "text-[14px] text-unknown" : r.value.length > 22 ? "text-[14px] font-semibold" : "font-display text-[17px] font-bold"}`}>{r.value ?? empty}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The public facts as a coach reads them, side by side. A fact the player corrected carries his mark and its day. */
export function FactGrid({ rows, on }: { rows: Row[]; on: string }) {
  const own = rows.filter((r) => r.by === "player");
  return (
    <>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-3">
        {rows.map((r) => (
          <div key={r.key} className={r.by === "player" ? "-m-2 rounded-md bg-flagsoft p-2" : ""}>
            <dt className="flex items-center gap-1.5 text-[13.5px] text-muted"><Mark by={r.by} size={13} />{r.label}</dt>
            <dd className="mt-0.5 font-display text-[19px] font-bold leading-tight">{r.value}</dd>
          </div>
        ))}
      </dl>
      <ul className="mt-5 flex flex-col gap-1 border-t border-line pt-3 text-[13.5px] text-muted">
        <li className="flex items-center gap-1.5"><Mark by="school" size={13} />From school rosters and statistics, last looked {on}</li>
        {own.map((r) => <li key={r.key} className="flex items-start gap-1.5"><span className="mt-[2px]"><Mark by="player" size={13} /></span>{r.label}: {r.who?.toLowerCase().startsWith("from the player") ? `from you, ${r.who.slice("From the player, ".length)}` : r.who}</li>)}
      </ul>
    </>
  );
}
const Eye = ({ open }: { open: boolean }) => (
  <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
    <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" /><circle cx="12" cy="12" r="2.8" />{open ? null : <path d="M4 20L20 4" />}
  </svg>
);
/** Who learns one thing: an open eye or a struck one, with the words under it. */
export function WhoSees({ items }: { items: { who: string; sees: boolean; text: string }[] }) {
  return (
    <ul className="grid grid-cols-2 gap-2.5 lg:grid-cols-4">
      {items.map((x) => (
        <li key={x.who} className={`rounded-lg border p-3.5 ${x.sees ? "border-pine bg-moss text-pine" : "border-line bg-soft text-muted"}`}>
          <Eye open={x.sees} /><b className="mt-1.5 block text-[15px] text-ink">{x.who}</b><span className={`block text-[13.5px] leading-snug ${x.sees ? "font-semibold" : ""}`}>{x.text}</span>
        </li>
      ))}
    </ul>
  );
}
