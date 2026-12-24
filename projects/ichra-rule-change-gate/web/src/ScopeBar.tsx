import { AREAS } from "./core/gate";
import { YEARS } from "./core/rulebook";
import type { Area, Scope } from "./core/types";

export function ScopeBar({ scope, declared, onChange }: { scope: Scope; declared: Scope; onChange: (s: Scope) => void }) {
  const widened = JSON.stringify(scope) !== JSON.stringify(declared);
  const toggle = (a: Area) => onChange({ ...scope, areas: (Object.keys(AREAS) as Area[]).filter((x) => (x === a) !== scope.areas.includes(x)) });
  return (
    <fieldset className="scope">
      <legend>This change may touch</legend>
      {(Object.keys(AREAS) as Area[]).map((a) => (
        <label key={a}><input type="checkbox" checked={scope.areas.includes(a)} onChange={() => toggle(a)} /> {a}</label>
      ))}
      <label>Pay{" "}
        <select value={scope.payType} onChange={(e) => onChange({ ...scope, payType: e.target.value as Scope["payType"] })}>
          <option value="any">everyone</option><option value="hourly">hourly</option><option value="salary">salaried</option>
        </select>
      </label>
      <label>Market{" "}
        <select value={scope.market} onChange={(e) => onChange({ ...scope, market: e.target.value as Scope["market"] })}>
          <option value="any">both</option><option value="on">on-Exchange</option><option value="off">off-Exchange</option>
        </select>
      </label>
      <label>Plan year{" "}
        <select value={scope.planYear} onChange={(e) => onChange({ ...scope, planYear: e.target.value === "any" ? "any" : Number(e.target.value) })}>
          <option value="any">all</option>{Object.keys(YEARS).map((y) => <option key={y}>{y}</option>)}
        </select>
      </label>
      <label>Allowance{" "}
        <select value={scope.agePricing} onChange={(e) => onChange({ ...scope, agePricing: e.target.value as Scope["agePricing"] })}>
          <option value="any">all classes</option><option value="flat">flat classes</option><option value="by age">by-age classes</option>
        </select>
      </label>
      {widened && <span className="stale">Differs from what the author declared <button onClick={() => onChange(declared)}>Use the declared scope</button></span>}
    </fieldset>
  );
}
