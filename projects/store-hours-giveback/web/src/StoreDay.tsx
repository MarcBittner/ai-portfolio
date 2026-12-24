import { useMemo, useState } from "react";
import { hours, usd } from "./engine/brief";
import { merge, shiftProblem } from "./engine/csv";
import type { StorePlan } from "./engine/plan";
import { TASK_LABEL } from "./engine/standards";
import { hhmm, on } from "./engine/time";
import { DAYS, type DayResult, type Reason, type Shift, type Standards, type Store, type Task } from "./engine/types";
import { hoursOf, paidHours, reasonFor, runWeek } from "./engine/week";
import { NumberField } from "./parts";
import { changePay } from "./engine/fixes";
import { useFixes } from "./useWorker";
import type { RepairNote } from "./worker";

type View = "base" | "plan" | "flat";

function explain(reason: Reason, t: Task, store: Store): string {
  const between = `between ${hhmm(t.from)} and ${hhmm(t.to)}`;
  const readers = store.readers === 1 ? "one RFID reader" : `${store.readers} RFID readers`;
  const waits = t.after === "count" ? " It waits for the count." : t.after === "receive" ? " It waits for the delivery to be received." : "";
  if (reason === "people") return `Too few people are free ${between}. More people at that time would fix it.${waits}`;
  if (reason === "reader") return `The store has ${readers}, and that is the limit ${between}. More people would not help. One more reader would.${waits}`;
  if (reason === "either") return `The count and the work after it share ${readers} and few people ${between}. One more reader would fix it, and so would more people at that time.${waits}`;
  if (reason === "both") return `It needs one more reader and more people ${between}.${waits}`;
  return `There is not enough time ${between}, even with unlimited people and one more reader.${waits}`;
}

interface Props {
  stores: Store[]; row: StorePlan | undefined; store: Store; std: Standards; daysAhead: number; day: number; log: string[]; repair: RepairNote | undefined;
  pick: (name: string) => void; setDay: (d: number) => void; change: (next: Store, note?: string[], pay?: number) => void; back: () => void;
}

export function StoreDay({ stores, row, store, std, daysAhead, day, log, repair, pick, setDay, change, back }: Props) {
  const [view, setView] = useState<View>("base");
  const base = useMemo(() => runWeek(store, std, store.shifts), [store, std]);
  const week = view === "base" || !row ? base : row[view].week;
  const shifts = view === "base" || !row ? store.shifts : row[view].shifts;
  const r = week.days[day];
  const job = useMemo(() => ({ kind: "fixes" as const, store, std, daysAhead }), [store, std, daysAhead]);
  const { fixes, failed } = useFixes(job);
  const open = r.tasks.filter((t) => t.placed < t.need);

  return (
    <>
      <div className="head-row">
        <button className="link" onClick={back}>Back to the decision</button>
        <select aria-label="Store" value={store.name} onChange={(e) => pick(e.target.value)}>
          {stores.map((s) => <option key={s.name}>{s.name}</option>)}
        </select>
      </div>
      <section className="answer">
        <h1>{store.name}: {base.brokenDays.length ? <>the routine does not fit on <b className="red">{base.brokenDays.length === 7 ? "any day" : base.brokenDays.map((d) => DAYS[d]).join(", ")}</b>.</> : "the routine fits every day."}</h1>
        <p>{store.format}. {hours(base.paidHours)} on the roster, {store.readers} RFID {store.readers === 1 ? "reader" : "readers"}, staff in the building from {hhmm(store.access)}, carrier collects at {hhmm(store.cutoff)}.
          {base.loss.total >= 1 && <> Work left undone or not planned costs about {usd(base.loss.total)} a week.</>}</p>
      </section>

      <section>
        <div className="tabs" role="group" aria-label="Day">
          {DAYS.map((d, i) => (
            <button key={d} aria-pressed={i === day} className={week.brokenDays.includes(i) ? "broken" : ""} onClick={() => setDay(i)}>
              {d}<small>{week.days[i].closed ? "closed" : week.brokenDays.includes(i) ? "does not fit" : "fits"}</small>
            </button>
          ))}
        </div>
        <div className="field">
          <label htmlFor="view">Roster shown</label>
          <select id="view" value={view} onChange={(e) => setView(e.target.value as View)}>
            <option value="base">Current roster</option>
            {row && <option value="plan">After this plan ({hours(row.plan.hours)} out)</option>}
            {row && <option value="flat">After the flat cut ({hours(row.flat.hours)} out)</option>}
          </select>
        </div>
        {r.closed ? <p>{store.name} does not trade on {DAYS[day]}.</p> : <Strip store={store} day={day} r={r} />}
        {open.map((t) => (
          <p key={t.id} className="break"><b>{TASK_LABEL[t.id]}: {hours((t.need - t.placed) / 2)} of {hours(t.need / 2)} does not fit.</b> {explain(reasonFor(store, std, day, shifts, t), t, store)}
            {t.id === "count" && " A half-done count corrects nothing, so none is planned and accuracy keeps falling."}</p>
        ))}
        {r.coverShort > 0 && <p className="break"><b>Selling cover: {hours(r.coverShort / 2)} short.</b> The red numbers in the first row are half hours with fewer people than the traffic needs.</p>}
        {!r.closed && !open.length && !r.coverShort && <p className="fine">Everything fits. {hours(r.spare / 2)} of people time is left over in half hours across the day.</p>}
      </section>

      {base.brokenDays.length > 0 && (
        <section>
          <h2>What would fix it</h2>
          <p className="lead">Each line is one change on the days that break. The whole week was run again with it.</p>
          {failed ? <p className="break">The calculation stopped. Reload the page to run it again.</p> : !fixes ? <p>Running the week with each change...</p> : fixes.length === 0 ? <p>No single change makes this week better. Edit the roster or the store below.</p> : (
            <div className="scroll">
              <table className="fixes">
                <thead><tr><th>Change</th><th>Then</th><th className="num">Labor</th><th className="num">Week gains</th><th /></tr></thead>
                <tbody>
                  {fixes.map((f) => (
                    <tr key={f.kind}>
                      <td className="why">{f.text}{f.oneOff > 0 && <small>{f.kind === "reader" ? `${usd(f.oneOff)} a week for the reader` : `${usd(f.oneOff)} change pay inside the notice period`}</small>}</td>
                      <td className={f.fits ? "then green" : "then red"}>{f.fits ? "fits all week" : `still breaks ${on(f.week.brokenDays)}`}</td>
                      <td className="num" data-label="Labor">{f.hours > 0 ? "+" : ""}{hours(f.hours)}</td>
                      <td className="num" data-label="Week gains">{usd(f.net)}</td>
                      <td className="act"><button onClick={() => { setView("base"); change(f.store, [f.text], changePay(f)); }}>Apply</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {repair && repair.steps.length > 1 && (
            <div className="buttons">
              <button className="second" onClick={() => { setView("base"); change(repair.result, repair.steps, repair.pay); }}>
                {repair.fits ? "Repair the week" : "Take the best changes"} in {repair.steps.length} steps ({repair.hours >= 0 ? "+" : ""}{hours(repair.hours)}{repair.readers ? `, +${repair.readers} reader` : ""})
              </button>
            </div>
          )}
        </section>
      )}
      {log.length > 0 && <section><h2>Changes you applied</h2><ol>{log.map((l, i) => <li key={i}>{l}</li>)}</ol></section>}

      <section>
        <h2>Change the store</h2>
        <div className="grid">
          <NumberField label="RFID readers" value={store.readers} min={0} max={20} whole onSet={(n) => change({ ...store, readers: n })} />
          <NumberField label="Units on hand" value={store.unitsOnHand} min={0} max={500000} onSet={(n) => change({ ...store, unitsOnHand: n })} />
          <NumberField label="Units sold a day" value={store.unitsSold} min={0} max={20000} onSet={(n) => change({ ...store, unitsSold: n })} />
          <NumberField label="Online orders a day" value={store.onlineOrders} min={0} max={5000} onSet={(n) => change({ ...store, onlineOrders: n })} />
          <NumberField label="Visitors a day" value={store.visitors} min={0} max={50000} onSet={(n) => change({ ...store, visitors: n })} />
          <NumberField label="Accuracy lost a day without a count" unit="points" value={store.drift} min={0} max={10} onSet={(n) => change({ ...store, drift: n })} />
        </div>
        <fieldset>
          <legend>RFID count is on the routine</legend>
          {DAYS.map((d, i) => hoursOf(store, i) && (
            <label key={d} className="check"><input type="checkbox" checked={store.countDays[i]} onChange={() => change({ ...store, countDays: store.countDays.map((c, x) => (x === i ? !c : c)) })} />{d}</label>
          ))}
        </fieldset>
        {hoursOf(store, day) && <Roster key={store.name + day} store={store} day={day} change={(shifts) => { setView("base"); change({ ...store, shifts }); }} />}
      </section>
    </>
  );
}

function Strip({ store, day, r }: { store: Store; day: number; r: DayResult }) {
  const h = hoursOf(store, day)!;
  const slots = Array.from({ length: store.lastOut - store.access }, (_, i) => store.access + i);
  const doors = (s: number) => (s === h.open || s === h.close ? " door" : "");
  return (
    <>
      <div className="scroll">
        <table className="strip">
          <thead>
            <tr><th>People per half hour</th>{slots.map((s) => <th key={s} className={doors(s)}>{s % 2 ? "" : <span>{Math.floor(s / 2)}</span>}</th>)}<th className="sum">Done</th></tr>
          </thead>
          <tbody>
            <tr><th>In the store, after meals</th>{slots.map((s) => <td key={s} className={(r.onShift[s] < r.cover[s] ? "short" : "") + doors(s)}>{r.onShift[s] || ""}</td>)}<td className="sum" /></tr>
            <tr><th>Needed on the selling floor</th>{slots.map((s) => <td key={s} className={(r.cover[s] ? "cover" : "") + doors(s)}>{r.cover[s] || ""}</td>)}<td className="sum">{r.coverShort ? `${hours(r.coverShort / 2)} short` : "covered"}</td></tr>
            {r.tasks.map((t) => (
              <tr key={t.id} className={t.placed < t.need ? "missing" : ""}>
                <th>{TASK_LABEL[t.id]}</th>
                {slots.map((s) => <td key={s} className={(t.at[s] ? "work" : s >= t.from && s < t.to ? "may" : "") + doors(s)}>{t.at[s] || ""}</td>)}
                <td className="sum">{hours(t.placed / 2)} of {hours(t.need / 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="note">Pale cells: when the job may run. Dark cells: when it runs, and with how many people. Lines: doors open and close. Jobs are listed in the order they are protected.</p>
    </>
  );
}

function Roster({ store, day, change }: { store: Store; day: number; change: (s: Shift[]) => void }) {
  const today = store.shifts.filter((s) => s.day === day);
  const others = store.shifts.filter((s) => s.day !== day);
  const [draft, setDraft] = useState({ start: store.access, end: Math.min(store.access + 8, store.lastOut), people: 1 });
  const times = Array.from({ length: store.lastOut - store.access + 1 }, (_, i) => store.access + i);
  const [why, setWhy] = useState("");
  const put = (list: Shift[]) => {
    const problem = list.map((s) => shiftProblem(store, s)).find(Boolean);
    setWhy(problem ?? "");
    if (!problem) change(merge([...others, ...list]));
  };
  const pick = (label: string, value: number, set: (n: number) => void) => (
    <select aria-label={label} value={value} onChange={(e) => set(Number(e.target.value))}>{times.map((t) => <option key={t} value={t}>{hhmm(t)}</option>)}</select>
  );
  return (
    <>
      <h3>{DAYS[day]} roster, {hours(paidHours(today))} paid</h3>
      <div className="scroll">
        <table className="roster">
          <thead><tr><th>Start</th><th>End</th><th>People</th><th /></tr></thead>
          <tbody>
            {today.map((s, i) => {
              const set = (part: Partial<Shift>) => put(today.map((x, j) => (j === i ? { ...x, ...part } : x)));
              return (
                <tr key={`${s.start}-${s.end}`}>
                  <td>{pick("Start", s.start, (start) => set({ start }))}</td>
                  <td>{pick("End", s.end, (end) => set({ end }))}</td>
                  <td className="step">
                    <button aria-label={`One person fewer on ${hhmm(s.start)}-${hhmm(s.end)}`} onClick={() => (s.people > 1 ? set({ people: s.people - 1 }) : put(today.filter((_, j) => j !== i)))}>-</button>
                    <span>{s.people}</span>
                    <button aria-label={`One person more on ${hhmm(s.start)}-${hhmm(s.end)}`} onClick={() => set({ people: s.people + 1 })}>+</button>
                  </td>
                  <td><button className="link" onClick={() => put(today.filter((_, j) => j !== i))}>Remove</button></td>
                </tr>
              );
            })}
            <tr>
              <td>{pick("New shift start", draft.start, (start) => setDraft({ ...draft, start }))}</td>
              <td>{pick("New shift end", draft.end, (end) => setDraft({ ...draft, end }))}</td>
              <td>1</td>
              <td><button className="second" onClick={() => put([...today, { ...draft, day }])}>Add shift</button></td>
            </tr>
          </tbody>
        </table>
      </div>
      {why && <p className="bad" role="alert">Not changed: {why}.</p>}
    </>
  );
}
