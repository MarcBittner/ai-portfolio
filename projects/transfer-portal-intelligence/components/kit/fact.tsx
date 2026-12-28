import type { ReactNode } from "react";

/** Who stands behind a fact. Three marks and one for "nobody has said". */
export type By = "school" | "player" | "calc" | "unknown";
export const BY_TEXT: Record<By, string> = { school: "From the school or public record", player: "From the player", calc: "Worked out by us", unknown: "Nobody has said" };
const COLOR: Record<By, string> = { school: "text-school", player: "text-player", calc: "text-calc", unknown: "text-unknown" };
export const SRC: Record<string, { by: By; label: string; url?: string }> = {
  sdv: { by: "school", label: "Roster and statistics, SportsDataverse", url: "https://github.com/sportsdataverse" },
  ncaa: { by: "school", label: "NCAA statistics, SportsDataverse", url: "https://github.com/sportsdataverse" },
  cfbd: { by: "school", label: "CollegeFootballData", url: "https://collegefootballdata.com" },
  cbbd: { by: "school", label: "CollegeBasketballData", url: "https://collegebasketballdata.com" },
  calc: { by: "calc", label: "Worked out by us" },
};
export function Mark({ by, size = 14 }: { by: By; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" className={`${COLOR[by]} inline-block shrink-0 align-[-2px]`} role="img" aria-label={BY_TEXT[by]}>
      {by === "school" ? <><circle cx="8" cy="8" r="7" fill="currentColor" /><path d="M4.7 8.2l2.2 2.2 4.3-4.6" stroke="#fff" strokeWidth="1.9" fill="none" strokeLinecap="round" strokeLinejoin="round" /></>
        : by === "player" ? <><circle cx="8" cy="5" r="3.2" fill="currentColor" /><path d="M1.8 14.6c.5-3.6 3-5.2 6.2-5.2s5.7 1.6 6.2 5.2z" fill="currentColor" /></>
        : by === "calc" ? <><circle cx="8" cy="8" r="6.4" fill="none" stroke="currentColor" strokeWidth="1.7" strokeDasharray="2.6 2" /><path d="M5.2 6.6h5.6M5.2 9.7h5.6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></>
        : <><circle cx="8" cy="8" r="6.4" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M5.4 8h5.2" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></>}
    </svg>
  );
}
export const day = (d: string | null | undefined, year = true) => {
  if (!d) return "";
  const x = new Date(`${d.slice(0, 10)}T12:00:00Z`);
  return Number.isNaN(x.getTime()) ? "" : x.toLocaleDateString("en-US", { month: "short", day: "numeric", ...(year ? { year: "numeric" } : {}), timeZone: "UTC" });
};
/** One fact: what it is, its value, who says so, since when. `children` holds a longer note. */
export function Fact({ label, value, by, who, on, note, tone, children }: { label: string; value: ReactNode; by: By; who?: string; on?: string | null; note?: string; tone?: "good" | "warn"; children?: ReactNode }) {
  const empty = value == null || value === "";
  const b: By = empty ? "unknown" : by;
  return (
    <div className="border-b border-line/70 py-2.5 last:border-b-0">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-4">
        <div className="min-w-0"><span className="block text-[14.5px] font-semibold">{label}</span><span className="flex items-start gap-1.5 text-[13px] leading-snug text-muted"><span className="mt-[1px]"><Mark by={b} size={13} /></span><span>{who ?? BY_TEXT[b]}{on ? `, ${day(on)}` : ""}</span></span></div>
        <span className={`max-w-[190px] text-right font-display text-[17px] font-bold leading-tight ${empty ? "text-unknown" : tone === "good" ? "text-pine" : tone === "warn" ? "text-warn" : b === "calc" ? "text-calc" : "text-ink"}`}>{empty ? "Unknown" : value}</span>
      </div>
      {note ? <p className="mt-1 text-[13.5px] text-muted">{note}</p> : null}
      {children}
    </div>
  );
}
export function Legend({ className = "" }: { className?: string }) {
  return (
    <ul className={`flex flex-wrap gap-x-5 gap-y-1.5 text-[13.5px] text-muted ${className}`}>
      {(["school", "player", "calc", "unknown"] as By[]).map((b) => <li key={b} className="inline-flex items-center gap-1.5"><Mark by={b} />{BY_TEXT[b]}</li>)}
    </ul>
  );
}
