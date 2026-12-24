import type { Analysis, BladeState, Cause, Status } from "./core/engine";

export const MARK: Record<Status, string> = { free: "", hold: "H", notify: "N", closed: "", defect: "×" };
export const PILE: Record<Status, string> = {
  free: "Free to ship", hold: "Hold in house", notify: "Shipped, tell the customer", closed: "Shipped, no action", defect: "Has the defect",
};
const ORDER: Status[] = ["defect", "hold", "notify", "free", "closed"];

interface Props {
  a: Analysis;
  selected: string | null;
  cause: Cause | null;
  planned: Set<string>;
  onSelect: (serial: string) => void;
}

export function BladeMap({ a, selected, cause, planned, onSelect }: Props) {
  const lanes = new Map<string, Map<number, BladeState[]>>();
  for (const b of a.blades) {
    const lane = lanes.get(b.furnace) ?? new Map<number, BladeState[]>();
    lanes.set(b.furnace, lane.set(b.run, [...(lane.get(b.run) ?? []), b]));
  }
  const drift = new Set(
    a.causes.filter((c) => c.step === "furnace" && !c.byHand).flatMap((c) => c.runs.map((r) => `${c.value}/${r}`)),
  );
  const shares = (b: BladeState) =>
    cause && b[cause.step] === cause.value && (cause.step !== "furnace" || cause.cleared || cause.runs.includes(b.run));
  return (
    <section className="panel map">
      <h2>Every blade, by furnace run in pour order</h2>
      <ul className="legend">
        {ORDER.map((s) => <li key={s}><i className={`cell ${s}`}>{MARK[s]}</i> {PILE[s]}</li>)}
        <li><i className="cell planned" /> In the inspection plan</li>
        <li><i className="swatch" /> Furnace drift not excluded</li>
      </ul>
      {[...lanes].map(([furnace, runs]) => (
        <div className="lane" key={furnace}>
          <h3>{furnace}</h3>
          <div className="runs">
            {[...runs].sort(([x], [y]) => x - y).map(([run, blades]) => (
              <div key={run} className={`run ${drift.has(`${furnace}/${run}`) ? "drift" : ""}`}>
                <span>Run {run}</span>
                <div className="cells">
                  {blades.map((b) => (
                    <button key={b.serial} type="button" title={`${b.serial}: ${PILE[b.status]}`}
                      aria-label={`Blade ${b.serial}, ${PILE[b.status]}`} aria-pressed={selected === b.serial}
                      className={`cell ${b.status} ${planned.has(b.serial) ? "planned" : ""} ${cause && !shares(b) ? "dim" : ""}`}
                      onClick={() => onSelect(b.serial)}>{MARK[b.status]}</button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </section>
  );
}
