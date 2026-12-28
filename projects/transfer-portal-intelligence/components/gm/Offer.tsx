"use client";
import { useState } from "react";
import { Act } from "@/components/Act";
import { usd } from "@/lib/priv";
import { KIND, MoneyBar } from "./Slots";

export interface Gap { pos: string; word: string; open: number; mid: number | null }
/** The offer and what it does to the money, live. It shows the range and never a figure for the man. */
export function Offer({ id, plan, range, start, taken, others, budget, gaps, inPlan }: { id: string; plan: string; range: { low: number; mid: number; high: number; n: number } | null; start: number; taken: number; others: number; budget: number; gaps: Gap[]; inPlan: boolean }) {
  const max = Math.min(5000, Math.ceil(Math.max(range ? range.high * 1.6 : 0, start * 1.5, 100) / 50) * 50);
  const [offer, setOffer] = useState(start);
  const left = budget - taken - others - offer, at = (v: number) => `${Math.min(100, Math.max(0, (100 * (v - 5)) / (max - 5)))}%`;
  const valid = offer >= 5 && offer <= 5000;
  const open = gaps.reduce((s, g) => s + g.open, 0);
  const need = gaps.reduce((s, g) => s + g.open * (g.mid ?? 0), 0);
  return (
    <div>
      <div className="grid gap-x-8 gap-y-4 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div>
          <label className="field">Your offer, thousands of dollars a year
            <input type="number" inputMode="numeric" min={5} max={5000} step={5} value={offer || ""} onChange={(e) => setOffer(Math.round(Number(e.target.value)))} className="num w-[150px] !text-[24px] font-bold" />
          </label>
          <input type="range" min={5} max={max} step={5} value={offer || 5} onChange={(e) => setOffer(Number(e.target.value))} aria-label="Offer" className="mt-2 h-[34px] w-full accent-[rgb(var(--accent))]" />
          {range ? (
            <>
              <div className="relative mx-[8px] h-[14px] rounded-[4px] bg-soft" role="img" aria-label={`Pay range ${usd(range.low)} to ${usd(range.high)}, middle ${usd(range.mid)}`}>
                <span className="absolute inset-y-0 rounded-[4px] bg-accent/40" style={{ left: at(range.low), width: `calc(${at(range.high)} - ${at(range.low)})` }} />
                <span className="absolute -inset-y-[3px] w-[3px] -translate-x-1/2 bg-accent" style={{ left: at(range.mid) }} />
              </div>
              <p className="mt-2 text-[14px]"><b>{offer < range.low ? "Below what others pay." : offer > range.high ? "Above what others pay." : "Inside what others pay."}</b> Players in his position and tier get <span className="num">{usd(range.low)} to {usd(range.high)}</span>, from {range.n} contracts.</p>
            </>
          ) : <p className="mt-1 text-[14px] text-muted">Not enough players to show a range for his position and tier.</p>}
        </div>
        <div aria-live="polite">
          <p className="label">Left after this</p>
          <p className={`num font-display text-[38px] font-extrabold leading-none ${left < 0 ? "text-bad" : "text-deep"}`}>{left < 0 ? `${usd(-left)} over` : usd(left)}</p>
          <p className="mt-2 text-[14.5px]">{left < 0 ? "Lower the offer, or take somebody out of the plan." : open ? <>That is for {open} more open {open === 1 ? "spot" : "spots"}. {need ? <>Filling {open === 1 ? "it with a starter" : "them all with starters"} would take about <b className="num">{usd(Math.round(need / 10) * 10)}</b>{need > left ? <b className="text-warn">, more than you have.</b> : ", so it fits."}</> : null}</> : "No other spot is open."}</p>
        </div>
      </div>
      <div className="mt-5">
        <MoneyBar budget={budget} parts={[
          { key: "taken", label: "Signed and promised", v: taken, cls: KIND.signed },
          ...(others ? [{ key: "others", label: `Others in Plan ${plan}`, v: others, cls: KIND.promised }] : []),
          { key: "offer", label: "This offer", v: offer || 0, cls: KIND.new },
          { key: "left", label: left < 0 ? "Over" : "Left", v: Math.abs(left), cls: left < 0 ? "bg-bad" : KIND.open },
        ]} />
      </div>
      <div className="mt-4">
        <Act op="gm.plan.sign" input={{ plan, id, offer }} label={inPlan ? `Change the offer in Plan ${plan}` : `Add to Plan ${plan}`} className="btn w-full sm:w-auto" disabled={!valid} />
      </div>
    </div>
  );
}
