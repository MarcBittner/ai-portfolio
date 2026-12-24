import type { Report, RowState, State } from "./core/gate";

export const STATES: Record<State, { mark: string; label: string }> = {
  break: { mark: "×", label: "Breaks a rule" },
  outside: { mark: "!", label: "Changes outside the scope" },
  intended: { mark: "•", label: "Changes as described" },
  fixed: { mark: "✓", label: "Today's rule break is gone" },
  today: { mark: "○", label: "Already breaks a rule today" },
  same: { mark: "", label: "No change" },
};
const ORDER = Object.keys(STATES) as State[];
const MAX_SHOWN = 600;

function Squares({ rows, selected, onSelect }: { rows: RowState[]; selected: string; onSelect: (id: string) => void }) {
  return (
    <div className="squares">
      {rows.map((r) => (
        <button
          key={r.person.id}
          className={`sq ${r.state}`}
          aria-pressed={r.person.id === selected}
          aria-label={`${r.person.id}: ${STATES[r.state].label}`}
          title={`${r.person.id}: ${STATES[r.state].label}`}
          onClick={() => onSelect(r.person.id)}
        >
          {STATES[r.state].mark}
        </button>
      ))}
    </div>
  );
}

export function PeopleMap({ report, selected, onSelect }: { report: Report; selected: string; onSelect: (id: string) => void }) {
  const sorted = [...report.book].sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state));
  const shown = sorted.slice(0, MAX_SHOWN);
  const classes = new Map<string, RowState[]>();
  for (const r of report.book) if (!classes.has(r.plan.id)) classes.set(r.plan.id, []);
  for (const r of shown) classes.get(r.plan.id)!.push(r);
  const edges = [...report.edges].sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state));
  const present = ORDER.filter((s) => [...report.book, ...report.edges].some((r) => r.state === s));

  return (
    <section className="panel" aria-labelledby="map-title">
      <h2 id="map-title">Who this change moves</h2>
      <p className="legend">
        {present.map((s) => (
          <span key={s}><i className={`sq ${s}`} aria-hidden="true">{STATES[s].mark}</i> {STATES[s].label}</span>
        ))}
      </p>
      {[...classes.values()].filter((rows) => rows.length).map((rows) => (
        <div className="class" key={rows[0].plan.id}>
          <h3>{rows[0].plan.employer}, {rows[0].plan.className.toLowerCase()}
            <small> plan year from {rows[0].plan.start}, {rows[0].plan.agePricing === "by age" ? "allowance by age" : "flat allowance"}</small>
          </h3>
          <Squares rows={rows} selected={selected} onSelect={onSelect} />
        </div>
      ))}
      {sorted.length > MAX_SHOWN && <p className="note">Showing {MAX_SHOWN} of {sorted.length} people, rule breaks first.</p>}
      <div className="class edges">
        <h3>Edge cases<small> not on the census: the next hire who sits on a limit</small></h3>
        <Squares rows={edges} selected={selected} onSelect={onSelect} />
      </div>
    </section>
  );
}
