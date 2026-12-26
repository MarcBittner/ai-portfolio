import { addDays, say } from "./dates.ts";
import { asked, FREELANCE_WEEKS } from "./plan.ts";
import { CRAFTS } from "./types.ts";
import type { Expected, Plan, Studio } from "./types.ts";

const WEEKS = 8;

export function CrewLoad({ s, plan, expected }: { s: Studio; plan: Plan; expected: Expected }) {
  const table = asked(s, plan, WEEKS, expected);
  const there = (c: number, w: number) =>
    s.crew.days[c] + (w >= s.crew.lead[c] && w < s.crew.lead[c] + FREELANCE_WEEKS ? 5 * plan.freelance[c] : 0);
  const over = CRAFTS.map((name, c) => ({
    name, weeks: table[c].filter((d, w) => d > there(c, w) + 1e-6).length,
    days: table[c].reduce((sum, d, w) => sum + Math.max(0, d - there(c, w)), 0),
  })).filter((x) => x.weeks);
  const worst = [...over].sort((a, b) => b.days - a.days)[0];
  return (
    <section>
      <h2>{worst ? `${worst.name} are asked for more than they have in ${worst.weeks} of ${WEEKS} weeks` : `Nobody is asked for more than they have in the next ${WEEKS} weeks`}</h2>
      <div className="scroll">
        <table className="load">
          <thead><tr><th>Days asked of days there</th>{table[0].map((_, w) => <th key={w}>{say(addDays(s.monday, 7 * w))}</th>)}</tr></thead>
          <tbody>
            {CRAFTS.map((name, c) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                {table[c].map((d, w) => {
                  const cap = there(c, w);
                  const full = cap ? d / cap : d ? 9 : 0;
                  return (
                    <td key={w} className={full > 1.0001 ? "over" : full > 0.8 ? "near" : ""}>
                      <b>{Math.round(d)}</b> of {cap}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="fine">Asked is what every signed launch would use at full pace. Red weeks are where the order of the list decides who waits.</p>
    </section>
  );
}
