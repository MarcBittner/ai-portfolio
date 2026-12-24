import { Move } from "./Offers";
import type { Desk, Effect, LineError } from "./types";
import { count } from "./view";

export function Lines({ message, lines }: { message: string; lines: LineError[] }) {
  return <div className="notice bad block" role="alert"><b>{message}</b>{lines.length > 0 && <ul>{lines.map((l, i) => <li key={i}>Line {l.line}: {l.message}</li>)}</ul>}</div>;
}

export function Upload({ onText }: { onText: (text: string, problem?: string) => void }) {
  return (
    <label className="upload">Or open a CSV file
      <input type="file" accept=".csv,.txt,text/csv,text/plain" onChange={async (e) => {
        const f = e.target.files?.[0];
        e.target.value = "";
        if (!f) return;
        if (f.size > 400_000) onText("", "That file is over 400 KB. This demo takes smaller ones."); else onText(await f.text());
      }} />
    </label>
  );
}

export function EffectView({ desk, effect }: { desk: Desk; effect: Effect }) {
  const names = new Map(desk.dealers.map((d) => [d.id, d.name.replace(" Averic", "")]));
  return (
    <>
      <p className="sum"><b>{count(effect.changed, "vehicle")}</b> would change. {count(effect.holdsCleared, "hold")} cleared, {effect.holdsAdded} added. {count(effect.tooLow, "live offer")} would then be too low.</p>
      {effect.rows.length > 0 && <div className="scroll"><table className="rows">
        <thead><tr><th>Vehicle</th><th>Price</th><th>Finance / mo</th><th>Lease / mo</th><th>After this change</th></tr></thead>
        <tbody>{effect.rows.map((r) => (
          <tr key={r.dealer + r.stock}><td>{r.model} {r.trim}<small>{names.get(r.dealer)}, {r.stock}</small></td>
            {(["price", "finance", "lease"] as const).map((k) => <td key={k}><Move live={r.before} next={r.after} name={k} /></td>)}
            <td className="why">{r.state === "Held" ? `On hold. ${r.why}` : r.state === "Gone" ? "Comes off the site." : r.state === "Right" ? "The live offer is right." : `Cleared to publish. Live today: ${r.why}`}</td></tr>
        ))}</tbody>
      </table></div>}
      {effect.changed > effect.rows.length && <p className="hint">The first {effect.rows.length} are listed.</p>}
    </>
  );
}
