import { useState } from "react";
import { DateField, NumberField } from "./NumberField";
import { TablePanel } from "./TablePanel";
import type { Answer, Plan, Table, Terms, Total } from "./types";
import { against, CONSTRUCT, date, join, latest, look, many, money, month, needs, num, scale, shortDate, size } from "./view";

type Props = {
  plan: Plan; terms: Terms; picked: string; onPick: (t: string) => void; onTerms: (t: Partial<Terms>) => void;
  onAnswer: (t: string, a: Answer | null) => void; onAsk: (t: string) => void;
};

function Line({ name, total, terms, x }: { name: string; total: Total; terms: Terms; x: (d: string) => number }) {
  const from = x(terms.start), mid = x(total.built), to = x(total.off);
  return (
    <div className="line">
      <div className="who"><strong>{name}</strong><span>{many(total.tables, "table")}, {num(total.days)} engineer‑days</span></div>
      <div className="track" role="img" aria-label={`${name}: built by ${date(total.built)}, off on ${date(total.off)}, ${against(total, terms.renewal)} the license renews`}>
        <span className="build" style={{ left: `${from}%`, width: `${mid - from}%` }} />
        <span className="compare" style={{ left: `${mid}%`, width: `${to - mid}%` }} />
        <span className="renewal" style={{ left: `${x(terms.renewal)}%` }} />
      </div>
      <div className={total.in_time ? "end" : "end late"}><strong>{shortDate(total.off)}</strong><span>{money(total.cost)}</span></div>
    </div>
  );
}

const SHOWN = 60;

function Area({ name, tables, plan, picked, onPick }: { name: string; tables: Table[]; plan: Plan; picked: string; onPick: (t: string) => void }) {
  const [all, setAll] = useState(false);
  const shown = all ? tables : tables.slice(0, SHOWN);
  return (
    <div className="area"><h3>{name}</h3>
      <div className="blocks">
        {shown.map((t) => (
          <button key={t.name} className={`block ${look(t, plan)}`} aria-pressed={picked === t.name} style={{ minWidth: `min(100%, ${Math.min(330, 8 * Math.sqrt(t.size_gb))}px)` }}
            onClick={() => onPick(t.name)}>{t.name} <small>{size(t.size_gb)}</small></button>))}
        {shown.length < tables.length && <button className="block more" onClick={() => setAll(true)}>Show {tables.length - shown.length} more</button>}
      </div>
    </div>
  );
}

const LEGEND = [["moves", "Moves"], ["waiting", "No reader: ask its owner"], ["follows", "Only fills those"], ["agreed", "Left behind, owner agreed"]] as const;

export function Verdict({ plan, terms, picked, onPick, onTerms, onAnswer, onAsk }: Props) {
  const { total, everything: all } = plan;
  const lost = Object.keys(plan.lost);
  const x = scale(terms.start, latest(all.off, total.off, terms.renewal));
  const areas = new Map<string, Table[]>();
  for (const t of plan.tables) areas.set(t.area, [...(areas.get(t.area) ?? []), t]);
  const table = plan.tables.find((t) => t.name === picked) ?? plan.tables[0];
  const pick = (name: string) => {
    onPick(name);
    if (window.innerWidth <= 1040) document.querySelector(".estate > .panel")?.scrollIntoView();
  };
  const whole = plan.log_months.length;
  const spans = [3, 6, 12].filter((m) => m < whole);
  return (
    <>
      <section className={total.in_time ? "verdict" : "verdict late"} aria-live="polite">
        <h2>Move {total.tables} of {all.tables} tables, and the old warehouse is off on {date(total.off)}.</h2>
        <p className="lead">That is <strong>{against(total, terms.renewal)}</strong> the license renews{total.in_time ? "." : `, so ${money(terms.license)} is due for another term.`}
          {!total.in_time && (plan.engineers_needed ? ` ${many(plan.engineers_needed, "engineer")} would make it.` : " No team of up to 12 engineers can make it: the weeks of comparing or the start date have to change.")}
          {" "}Moving everything would end on {date(all.off)}{all.in_time ? ` and cost ${money(Math.abs(all.cost - total.cost))} ${all.cost >= total.cost ? "more" : "less"}.` : total.in_time ? ` and cost one more license: ${money(terms.license)}.` : "."}</p>
        <div className="lines">
          <Line name="Move what is used" total={total} terms={terms} x={x} />
          <Line name="Move everything" total={all} terms={terms} x={x} />
          <p className="keys"><span className="pair"><span className="k build" />build and test</span><span className="pair"><span className="k compare" />run both and compare</span><span className="pair"><span className="k renewal" />license renews {shortDate(terms.renewal)}</span></p>
        </div>
      </section>
      {lost.length > 0 && <p className="alarm" role="alert"><strong>{many(lost.length, "table")} would be lost.</strong> The last {plan.window.length} months of the log show no reader, but the whole log does: {join([...new Set(Object.values(plan.lost).flat())])} {needs([...new Set(Object.values(plan.lost).flat())])} {lost.length === 1 ? "it" : "them"}. <button className="link" onClick={() => onTerms({ months: 0 })}>Use the whole log</button></p>}
      {plan.empty_months.length > 0 && <p className="alarm">The log has no line for {plan.empty_months.length > 6 ? `${plan.empty_months.slice(0, 6).map(month).join(", ")} and ${many(plan.empty_months.length - 6, "more month")}` : join(plan.empty_months.map(month))}. A reader from those months would be missed.</p>}
      {plan.unlisted.length > 0 && <p className="alarm">Named in the SQL but not in the table list: {join(plan.unlisted.slice(0, 8))}{plan.unlisted.length > 8 && ` and ${plan.unlisted.length - 8} more`}. Planned without a size.</p>}
      <section className="terms" aria-label="What the plan rests on">
        <label className="field"><span>Months of query log to trust</span>
          <select value={terms.months} onChange={(e) => onTerms({ months: Number(e.target.value) })}>
            {spans.map((m) => <option key={m} value={m}>last {m}</option>)}
            {terms.months !== 0 && !spans.includes(terms.months) && <option value={terms.months}>last {terms.months}</option>}
            <option value={0}>whole log ({whole})</option>
          </select></label>
        <NumberField label="Engineers" value={terms.engineers} min={1} max={12} whole onSave={(engineers) => onTerms({ engineers })} />
        <DateField label="Start" value={terms.start} onSave={(start) => onTerms({ start })} />
        <DateField label="License renews" value={terms.renewal} onSave={(renewal) => onTerms({ renewal })} />
        <NumberField label="Weeks running both" value={terms.compare_weeks} min={0} max={26} whole onSave={(compare_weeks) => onTerms({ compare_weeks })} />
        <details><summary>Cost and testing</summary><div className="terms">
          <NumberField label="License for one more term" before="$" value={terms.license} min={0} max={1e9} onSave={(license) => onTerms({ license })} />
          <NumberField label="Engineer, per day" before="$" value={terms.day_rate} min={0} max={100000} onSave={(day_rate) => onTerms({ day_rate })} />
          <NumberField label="New platform, per month" before="$" value={terms.new_monthly} min={0} max={1e8} onSave={(new_monthly) => onTerms({ new_monthly })} />
          <NumberField label="Testing on top" after="%" value={terms.testing} min={0} max={300} onSave={(testing) => onTerms({ testing })} />
          <p className="muted rates">Planning figures, in days before testing: a table {plan.rates.table} plus {plan.rates.terabyte} for each TB, a job {plan.rates.job}, a view {plan.rates.view}, a reader {plan.rates.reader}.
            On top for each construct that has to be rewritten: {join(Object.entries(plan.constructs).filter(([, d]) => d >= 0.25).map(([c, d]) => `${CONSTRUCT[c]} ${d}`))}.</p>
        </div></details>
      </section>
      <section>
        <h2>Every table in the old warehouse</h2>
        <p className="keys">{LEGEND.map(([k, words]) => <span key={k} className="pair"><span className={`k block ${k}`} />{words}</span>)}</p>
        <div className="estate">
          <div>{[...areas].map(([name, tables]) => <Area key={name} name={name} tables={tables} plan={plan} picked={table.name} onPick={pick} />)}</div>
          <TablePanel plan={plan} table={table} answer={terms.owners[table.name]} onPick={onPick} onAnswer={onAnswer} onAsk={onAsk} />
        </div>
      </section>
    </>
  );
}
