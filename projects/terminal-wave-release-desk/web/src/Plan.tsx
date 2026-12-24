import { type Board, money, needsText } from "./domain/advice";
import { showDay, weekStart } from "./domain/dates";
import { HORIZON, type Reason, type Wave, explainCell, reasonsAgainst, unitsOf, waveCost } from "./domain/plan";
import { NumberField } from "./ui";

export interface Cell { id: string; week: number }
const WEEKS = Array.from({ length: HORIZON }, (_, i) => i + 1);

const short = (r: Reason): string =>
  r.kind === "stock" ? `${r.model}\u00a0−${r.short}` : { closed: "busy season", certified: "not certified", confirmed: "unconfirmed", staging: "staging full" }[r.kind];

export function PlanGrid({ board, today, picked, onPick }: { board: Board; today: number; picked: Cell; onPick: (c: Cell) => void }) {
  const { input, plan } = board;
  return (
    <div className="scroll">
      <table className="grid">
        <thead>
          <tr>
            <th scope="col">Wave</th>
            {WEEKS.map((w) => <th scope="col" key={w}>{w === 1 && <small>this week</small>}{weekStart(today, w)}</th>)}
            <th scope="col" className="num">Delay cost</th>
          </tr>
        </thead>
        <tbody>
          {input.waves.map((wave) => {
            const at = plan.weeks[wave.id];
            const late = at === null || at > wave.promisedWeek;
            return (
              <tr key={wave.id}>
                <th scope="row">
                  <b>{wave.id}</b>
                  <small>{needsText(wave)}{at === null ? ". No possible week in 8" : ""}</small>
                </th>
                {WEEKS.map((week) => {
                  const chosen = at === week;
                  const why = chosen ? [] : reasonsAgainst(input, plan.weeks, wave.id, week);
                  const main = why.find((r) => r.kind !== "staging") ?? why[0];
                  const kind = chosen ? (late ? "ship late" : "ship") : why.some((r) => r.kind === "closed") ? "closed" : main ? "no" : "free";
                  const on = picked.id === wave.id && picked.week === week;
                  const text = chosen ? `${unitsOf(wave)}\u00a0ship` : main ? short(main) : "open";
                  return (
                    <td key={week}>
                      <button
                        className={`cell ${kind}${on ? " on" : ""}`} aria-pressed={on}
                        aria-label={`${wave.id}, week of ${weekStart(today, week)}: ${text}${wave.promisedWeek === week ? ", promised" : ""}`}
                        onClick={() => onPick({ id: wave.id, week })}
                      >
                        {text}
                        {wave.promisedWeek === week && <i>promised</i>}
                        {plan.pins[wave.id] === week && <i>locked</i>}
                      </button>
                    </td>
                  );
                })}
                <td className="num">{money(waveCost(wave, at))}</td>
              </tr>
            );
          })}
        </tbody>
        <tbody className="shelf">
          {Object.entries(board.shelf).map(([model, weeks]) => (
            <tr key={model}>
              <th scope="row">{model} left on the shelf <small>keep {input.models[model].reserve} for swaps</small></th>
              {WEEKS.map((w) => (
                <td key={w} className={`num${weeks[w] < input.models[model].reserve ? " low" : ""}`}>{weeks[w]}</td>
              ))}
              <td />
            </tr>
          ))}
        </tbody>
      </table>
      <p className="quiet note">Shelf counts are after the waves leave. Red: swaps have eaten into the reserve, and no wave using that model may ship that week.</p>
    </div>
  );
}

export function CellDetail({ board, today, picked, onPin, onUnpin, onWave }: {
  board: Board; today: number; picked: Cell;
  onPin: (c: Cell) => void; onUnpin: (id: string) => void; onWave: (w: Wave) => void;
}) {
  const { input, plan } = board;
  const wave = input.waves.find((w) => w.id === picked.id);
  if (!wave) return null;
  const info = explainCell(input, plan, wave.id, picked.week);
  const when = (w: number) => weekStart(today, w);
  const pinned = plan.pins[wave.id] === picked.week;
  return (
    <aside className="detail" aria-live="polite">
      <h3>{wave.id}, week of {weekStart(today, picked.week)}</h3>
      {info.chosen ? (
        <>
          <p className="good">{unitsOf(wave)} terminals ship to {wave.merchants} merchants. All rules are met.</p>
          {pinned
            ? <button onClick={() => onUnpin(wave.id)}>Remove the lock</button>
            : <button onClick={() => onPin(picked)}>Lock this date</button>}
          <p>Cost of delay in this plan: <b>{money(plan.cost)}</b></p>
        </>
      ) : (
        <>
          {info.reasons.length > 0 && <ul>{info.reasons.map((r) => <li key={r.text}>{r.text}</li>)}</ul>}
          {info.whatIf ? (
            <div className="whatif">
              <p>
                It can still be done, and the whole plan {info.whatIf.extraCost > 0 ? <>costs <b>{money(info.whatIf.extraCost)} more</b></>
                  : info.whatIf.extraCost < 0 ? <>costs <b>{money(-info.whatIf.extraCost)} less</b></> : "costs the same"}.
              </p>
              {info.whatIf.moved.length > 0 && (
                <ul>{info.whatIf.moved.map((m) => <li key={m.id}>{m.to === null ? `${m.id} loses its slot${m.from === null ? "" : ` of ${when(m.from)}`}` : m.from === null ? `${m.id} gets a slot on ${when(m.to)}` : `${m.id} moves from ${when(m.from)} to ${when(m.to)}`}</li>)}</ul>
              )}
              <button onClick={() => onPin(picked)}>Ship anyway</button>
            </div>
          ) : info.locks.length ? <p className="bad">Not possible while {info.locks.join(", ")} {info.locks.length > 1 ? "are" : "is"} locked.</p>
            : <p className="bad">No plan can ship this wave in this week. Moving other waves does not help.</p>}
        </>
      )}
      <h4>Change the facts of this wave</h4>
      <div className="fields">
        <NumberField label={`Merchants confirmed, of ${wave.merchants}`} value={wave.confirmed} max={wave.merchants} onChange={(n) => onWave({ ...wave, confirmed: n })} />
        <NumberField label="Promised week, 1 to 8" value={wave.promisedWeek} min={1} max={HORIZON} onChange={(n) => onWave({ ...wave, promisedWeek: n })} />
        <NumberField label="Software certified from week" value={wave.certifiedWeek} min={1} max={52} onChange={(n) => onWave({ ...wave, certifiedWeek: n })} />
        <NumberField label="Cost of one week late, $" value={wave.delayCost} max={10_000_000} onChange={(n) => onWave({ ...wave, delayCost: n })} />
        {Object.entries(wave.needs).map(([m, n]) => (
          <NumberField key={m} label={`${m} units`} value={n} min={1} max={100_000} onChange={(v) => onWave({ ...wave, needs: { ...wave.needs, [m]: v } })} />
        ))}
      </div>
      <p className="quiet">Report date {showDay(today)} is the Monday of week 1.</p>
    </aside>
  );
}
