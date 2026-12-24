import type { ReactNode } from "react";
import { shortDate } from "../shared/explain.ts";
import type { Advice, Verdict } from "../shared/planner.ts";
import { addDays } from "../shared/rules.ts";
import type { FixId, Settings } from "../shared/types.ts";
import { NumberField } from "./Inputs.tsx";

const WORD: Record<Verdict, string> = { do: "Do", stop: "Stop", skip: "Skip", short: "No hands", live: "Live" };

interface Props {
  advice: Advice; settings: Settings; sql: Record<string, string>; canShip: boolean; busy: boolean; asOf: string;
  selected: FixId[]; onSelect: (ids: FixId[]) => void; onSettings: (s: Settings) => void; onShip: () => void; notice: ReactNode;
}

export function FixPlan({ advice, settings, sql, canShip, busy, asOf, selected, onSelect, onSettings, onShip, notice }: Props) {
  return (
    <section>
      <h2>Fixes in the sync worker</h2>
      <ul className="fixes">
        {advice.fixes.map(({ fix, verdict, step, reason }) => (
          <li key={fix.id}>
            <div className="fix-head">
              {canShip && verdict !== "live" && <input type="checkbox" aria-label={`Select ${fix.name}`} checked={selected.includes(fix.id)}
                onChange={(e) => onSelect(e.target.checked ? [...selected, fix.id] : selected.filter((x) => x !== fix.id))} />}
              <span className={`tag ${verdict}`}>{WORD[verdict]}</span><b>{fix.name}</b>
              {verdict !== "live" && <label className="days"><NumberField label={`Days for ${fix.name}`} value={settings.fixDays[fix.id]} min={0.5} max={10} step={0.5}
                onChange={(n) => onSettings({ ...settings, fixDays: { ...settings.fixDays, [fix.id]: n } })} /> days</label>}
            </div>
            <p className="small">{fix.what}</p>
            <p className="small">
              {step && <><b>{step.owner}{step.partner && ` with ${step.partner}`}</b>, {step.liveOn === null ? "but it cannot go live this week. " : `live ${shortDate(addDays(asOf, step.liveOn))}. `}</>}
              {reason}
            </p>
            {sql[fix.id] && <details><summary>SQL it adds</summary><pre>{sql[fix.id]}</pre></details>}
          </li>
        ))}
      </ul>
      {canShip && <div className="row"><button disabled={busy || !selected.length} onClick={onShip}>Ship selected fixes</button>
        <span className="small">Marks a finished fix as live. It is refused if it would make a matching wedding wrong.</span></div>}
      {notice}
    </section>
  );
}
