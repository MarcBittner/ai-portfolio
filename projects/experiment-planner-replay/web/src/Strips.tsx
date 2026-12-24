import type { Card, Claim, Plan, Run } from "./types";
import { parts, rangeText } from "./view";

const SHADES = ["#cfe0f5", "#9dc3ee", "#5f9fe4", "#257de0", "#0f4f9c"];

/** One line for each setting: what is measured, what the claims say, and where the next runs go. */
export function Strips({ card, runs, plan }: { card: Card; runs: Run[]; plan: Plan | null }) {
  const known = runs.filter((r) => r.result !== null);
  const low = Math.min(...known.map((r) => r.result!)), high = Math.max(...known.map((r) => r.result!));
  const shade = (v: number) => SHADES[Math.min(4, Math.floor(((v - low) / (high - low || 1)) * 5))];
  const kept = (plan?.claims ?? []).filter((c) => c.verdict === "keep");
  return (
    <div>
      <div className="key">
        <span><svg width="78" height="14" aria-hidden="true">{SHADES.map((s, i) => <circle key={s} cx={7 + i * 15} cy="7" r="5.5" fill={s} />)}</svg> measured, {low} to {high}</span>
        {plan && <span><i className="k pickkey" /> next runs</span>}
        {kept.length > 0 && <span><i className="k bandkey" /> range of a claim that steers</span>}
      </div>
      {card.factors.map((f, at) => {
        const [lo, hi] = card.ranges[at];
        const x = (v: number) => 2 + ((v - lo) / (hi - lo || 1)) * 96;
        const claim: Claim | undefined = kept.find((c) => c.factor === f);
        const [name, unit] = parts(card.names[f]);
        const stack = new Map<number, number>();
        const spot = (v: number) => { const n = stack.get(v) ?? 0; stack.set(v, n + 1); return n; };
        const sorted = [...known].sort((a, b) => a.result! - b.result!);
        const picks = new Map<number, number>();
        for (const p of plan?.picks ?? []) picks.set(p.settings[at], (picks.get(p.settings[at]) ?? 0) + 1);
        const tall = Math.max(1, ...card.factors.map(() => 1), ...[...count(sorted.map((r) => r.settings[at])).values()]);
        const step = Math.min(8, 40 / tall);
        return (
          <div className="strip" key={f}>
            <div className="stripname">{name}{unit && <small> {unit}</small>}</div>
            <div className="lane" role="img" aria-label={`${name}: ${known.length} runs measured${claim ? `, claim ${rangeText(card.names, claim)}` : ""}${plan ? `, next runs at ${[...picks.keys()].sort((a, b) => a - b).join(", ")}` : ""}`}>
              {claim && <div className="band" style={{ left: `calc(${x(Math.max(lo, claim.low))}% - 9px)`, width: `calc(${x(Math.min(hi, claim.high)) - x(Math.max(lo, claim.low))}% + 18px)` }} />}
              {sorted.map((r) => (
                <span key={r.id} className="dot" title={`${r.id}: ${name} ${r.settings[at]}, result ${r.result}`} style={{ left: `${x(r.settings[at])}%`, bottom: 22 + spot(r.settings[at]) * step, background: shade(r.result!) }} />
              ))}
              {[...picks].map(([v, n]) => <span key={v} className="pick" title={`${n} of the next runs at ${v}`} style={{ left: `${x(v)}%` }}>{n > 1 ? n : ""}</span>)}
            </div>
            <div className="ends"><span>{lo}</span><span>{hi}</span></div>
          </div>
        );
      })}
    </div>
  );
}

function count(values: number[]) {
  const out = new Map<number, number>();
  for (const v of values) out.set(v, (out.get(v) ?? 0) + 1);
  return out;
}
