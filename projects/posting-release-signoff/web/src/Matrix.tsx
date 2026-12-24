import type { Plan, Tally } from "./api";

const PLACES = [
  ["B", "Old version", "before the migration"],
  ["M", "Old version", "during the rollout"],
  ["N", "New version", ""],
  ["R", "Old version", "after a rollback"],
] as const;
const POSSIBLE = ["BB", "BM", "BN", "BR", "MM", "MN", "MR", "NM", "NN", "NR", "RR"];

export function Matrix({ plan, today, picked, pick }:
  { plan: Plan; today: Tally; picked: string; pick: (cell: string) => void }) {
  return (
    <div className="scroll">
      <table className="matrix">
        <caption>Row: who had the deposit first. Column: who got it last.</caption>
        <thead>
          <tr>
            <th scope="col">First handled by</th>
            {PLACES.map(([k, a, b]) => <th scope="col" key={k}>{a}<small>{b}</small></th>)}
          </tr>
        </thead>
        <tbody>
          {PLACES.map(([row, a, b]) => (
            <tr key={row}>
              <th scope="row">{a}<small>{b}</small></th>
              {PLACES.map(([col]) => {
                const cell = row + col;
                if (!POSSIBLE.includes(cell)) return <td key={cell} className="void" aria-label="not possible" />;
                if (cell === "BB") {
                  return <td key={cell} className="today">Today<small>{today.failed} of {today.total} fail</small></td>;
                }
                const t = plan.cells[cell];
                if (!t) return <td key={cell} className="void">cannot happen<small>queue is empty</small></td>;
                if (!t.failed) return <td key={cell} className="pass">Passes<small>{t.total} cases</small></td>;
                return (
                  <td key={cell} className="fail">
                    <button aria-pressed={picked === cell} onClick={() => pick(cell)}>
                      {t.failed} fail<small>of {t.total} cases</small>
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
