import { TIERS, usd, type Tier } from "@/lib/priv";

export interface Slot { key: string; tier: Tier; kind: "signed" | "promised" | "new"; name: string }
const HIGH = [30, 23, 16, 10];
export const KIND = { signed: "bg-accent", promised: "bg-accent/45", new: "bg-flag", open: "border border-dashed border-[#8fa297] bg-card" };

/** The places at one position next season: one block a player, taller for a higher tier, dashed where nobody is. */
export function Slots({ men, open, label }: { men: Slot[]; open: number; label: string }) {
  return (
    <span className="flex h-[30px] items-end gap-[4px]" role="img" aria-label={label}>
      {men.map((m) => <span key={m.key} title={`${m.name}, ${m.tier}`} className={`block w-[18px] rounded-[3px] ${KIND[m.kind]}`} style={{ height: HIGH[TIERS.indexOf(m.tier)] }} />)}
      {Array.from({ length: open }, (_, i) => <span key={`o${i}`} title="Open" className={`block h-[23px] w-[18px] rounded-[3px] ${KIND.open}`} />)}
    </span>
  );
}
export function SlotKey() {
  return (
    <p className="flex flex-wrap items-end gap-x-4 gap-y-1.5 text-[13.5px] text-muted">
      <span className="inline-flex items-end gap-1.5">
        <span className="flex items-end gap-[3px]" aria-hidden>{HIGH.map((h) => <span key={h} className="block w-[11px] rounded-[2px] bg-accent" style={{ height: h * 0.6 }} />)}</span>
        All-league, starter, rotation, depth
      </span>
      <span className="inline-flex items-center gap-1.5"><span className={`inline-block h-3 w-3 rounded-[3px] ${KIND.promised}`} />Promised, not signed</span>
      <span className="inline-flex items-center gap-1.5"><span className={`inline-block h-3 w-3 rounded-[3px] ${KIND.open}`} />Open</span>
    </p>
  );
}

export interface Part { key: string; label: string; v: number; cls: string }
/** One budget as one bar. Every part has its figure written under it. */
export function MoneyBar({ parts, budget, big = false }: { parts: Part[]; budget: number; big?: boolean }) {
  const scale = Math.max(budget, parts.reduce((s, p) => s + p.v, 0));
  return (
    <div>
      <div className={`flex gap-[2px] overflow-hidden rounded-[5px] ${big ? "h-[38px]" : "h-[18px]"}`} role="img" aria-label={`Of ${usd(budget)}: ${parts.map((p) => `${p.label} ${usd(p.v)}`).join(", ")}`}>
        {parts.map((p) => (p.v > 0 ? <span key={p.key} className={`block h-full ${p.cls}`} style={{ width: `${(100 * p.v) / scale}%` }} /> : null))}
      </div>
      <dl className={`mt-2 flex flex-wrap gap-x-6 gap-y-1.5 ${big ? "" : "text-[13.5px]"}`}>
        {parts.map((p) => (
          <div key={p.key} className="flex items-baseline gap-2">
            <span className={`inline-block h-3 w-3 shrink-0 self-center rounded-[3px] ${p.cls}`} aria-hidden />
            <dt className="text-[13.5px] text-muted">{p.label}</dt>
            <dd className={`num font-display font-bold ${big ? "text-[18px]" : "text-[15px]"}`}>{usd(p.v)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
